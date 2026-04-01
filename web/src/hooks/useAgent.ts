/**
 * useAgent — SSE streaming hook for Agent chat.
 *
 * Consumes events conforming to shared/schemas/agent_event.schema.json:
 *   thinking, text, tool_call, tool_result, artifact, error, session, usage, done
 */

import { useCallback, useEffect, useReducer, useRef } from 'react';
import { postChat, postInterrupt, getProjectSession, getSessionMessages } from '../lib/api';

// ── Event types matching agent_event.schema.json ──

export interface ThinkingEvent {
  type: 'thinking';
  content: string;
}

export interface TextEvent {
  type: 'text';
  content: string;
}

export interface ToolCallEvent {
  type: 'tool_call';
  call_id: string;
  tool: string;
  input: Record<string, unknown>;
}

export interface ToolResultEvent {
  type: 'tool_result';
  call_id: string;
  tool: string;
  output: string;
}

export interface ArtifactEvent {
  type: 'artifact';
  artifact_type: 'echarts' | 'mermaid' | 'table' | 'file';
  data: Record<string, unknown>;
}

export interface ErrorEvent {
  type: 'error';
  message: string;
  code: string;
}

export interface SessionEvent {
  type: 'session';
  session_id: string;
}

export interface UsageEvent {
  type: 'usage';
  input_tokens: number;
  output_tokens: number;
  /** 美元费用（仅 final=true 时携带） */
  total_cost_usd?: number;
  /** true = ResultMessage（轮次汇总，用于累加），false/undefined = 中间更新（仅刷新显示） */
  final?: boolean;
  /** SDK 实际使用的模型名 */
  model?: string;
}

export interface DoneEvent {
  type: 'done';
}

export type AgentEvent =
  | ThinkingEvent
  | TextEvent
  | ToolCallEvent
  | ToolResultEvent
  | ArtifactEvent
  | ErrorEvent
  | SessionEvent
  | UsageEvent
  | DoneEvent;

// ── Chat message model ──

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  /** Assembled full text (concatenated from text events) */
  content: string;
  /** Thinking content (concatenated from thinking events) */
  thinking?: string;
  /** Tool calls made during this turn */
  toolCalls?: ToolCallEvent[];
  /** Tool results received */
  toolResults?: ToolResultEvent[];
  /** Artifacts produced */
  artifacts?: ArtifactEvent[];
}

// ── State ──

export interface TokenUsage {
  /** 最新一轮的输入 token（近似当前上下文占用） */
  inputTokens: number;
  /** 会话累计输出 token */
  outputTokens: number;
  /** 会话累计费用（美元） */
  costUsd: number;
  /** SDK 实际使用的模型名 */
  model: string | null;
}

interface AgentState {
  messages: ChatMessage[];
  isRunning: boolean;
  error: string | null;
  sessionId: string | null;
  usage: TokenUsage | null;
  connectionStatus: 'idle' | 'connected' | 'reconnecting' | 'error';
}

type Action =
  | { type: 'SEND'; text: string }
  | { type: 'THINKING'; content: string }
  | { type: 'TEXT'; content: string }
  | { type: 'TOOL_CALL'; event: ToolCallEvent }
  | { type: 'TOOL_RESULT'; event: ToolResultEvent }
  | { type: 'ARTIFACT'; event: ArtifactEvent }
  | { type: 'DONE' }
  | { type: 'ERROR'; message: string }
  | { type: 'SET_SESSION'; id: string }
  | { type: 'SET_USAGE'; usage: TokenUsage; final: boolean }
  | { type: 'CLEAR' }
  | { type: 'LOAD_SESSION'; sessionId: string; messages?: ChatMessage[] }
  | { type: 'RECONNECTING' }
  | { type: 'CONNECTED' };

let msgIdCounter = 0;

const MAX_RETRIES = 2;
const RETRY_DELAY_MS = 1000;

function ensureAssistant(msgs: ChatMessage[]): ChatMessage[] {
  const last = msgs[msgs.length - 1];
  if (last && last.role === 'assistant') return msgs;
  return [
    ...msgs,
    { id: `msg-${++msgIdCounter}`, role: 'assistant', content: '', toolCalls: [], toolResults: [], artifacts: [] },
  ];
}

function updateLast(msgs: ChatMessage[], fn: (m: ChatMessage) => ChatMessage): ChatMessage[] {
  const copy = [...msgs];
  copy[copy.length - 1] = fn(copy[copy.length - 1]);
  return copy;
}

function reducer(state: AgentState, action: Action): AgentState {
  switch (action.type) {
    case 'SEND':
      return {
        ...state,
        isRunning: true,
        error: null,
        messages: [
          ...state.messages,
          { id: `msg-${++msgIdCounter}`, role: 'user', content: action.text },
        ],
      };

    case 'THINKING': {
      const msgs = ensureAssistant(state.messages);
      return {
        ...state,
        messages: updateLast(msgs, (m) => ({
          ...m,
          thinking: (m.thinking ?? '') + action.content,
        })),
      };
    }

    case 'TEXT': {
      const msgs = ensureAssistant(state.messages);
      return {
        ...state,
        messages: updateLast(msgs, (m) => ({
          ...m,
          content: m.content + action.content,
        })),
      };
    }

    case 'TOOL_CALL': {
      const msgs = ensureAssistant(state.messages);
      return {
        ...state,
        messages: updateLast(msgs, (m) => ({
          ...m,
          toolCalls: [...(m.toolCalls ?? []), action.event],
        })),
      };
    }

    case 'TOOL_RESULT': {
      const msgs = ensureAssistant(state.messages);
      return {
        ...state,
        messages: updateLast(msgs, (m) => ({
          ...m,
          toolResults: [...(m.toolResults ?? []), action.event],
        })),
      };
    }

    case 'ARTIFACT': {
      const msgs = ensureAssistant(state.messages);
      return {
        ...state,
        messages: updateLast(msgs, (m) => ({
          ...m,
          artifacts: [...(m.artifacts ?? []), action.event],
        })),
      };
    }

    case 'DONE':
      return { ...state, isRunning: false, connectionStatus: 'idle' };

    case 'ERROR':
      return { ...state, isRunning: false, error: action.message, connectionStatus: 'error' };

    case 'SET_SESSION':
      return { ...state, sessionId: action.id };

    case 'SET_USAGE': {
      const prev = state.usage;
      const model = action.usage.model || prev?.model || null;
      if (action.final) {
        // ResultMessage 轮次汇总：outputTokens 和 costUsd 跨轮累加
        return {
          ...state,
          usage: {
            inputTokens: action.usage.inputTokens,
            outputTokens: (prev?.outputTokens ?? 0) + action.usage.outputTokens,
            costUsd: (prev?.costUsd ?? 0) + action.usage.costUsd,
            model,
          },
        };
      }
      // 中间 AssistantMessage：仅替换显示值，不累加
      return {
        ...state,
        usage: {
          inputTokens: action.usage.inputTokens,
          outputTokens: prev?.outputTokens ?? 0,
          costUsd: prev?.costUsd ?? 0,
          model,
        },
      };
    }

    case 'CLEAR':
      return { messages: [], isRunning: false, error: null, sessionId: null, usage: null, connectionStatus: 'idle' };

    case 'LOAD_SESSION':
      return { messages: action.messages ?? [], isRunning: false, error: null, sessionId: action.sessionId, usage: null, connectionStatus: 'idle' };

    case 'RECONNECTING':
      return { ...state, connectionStatus: 'reconnecting' };

    case 'CONNECTED':
      return { ...state, connectionStatus: 'connected' };

    default:
      return state;
  }
}

// ── Hook ──

export function useAgent(projectId: string = 'default') {
  const [state, dispatch] = useReducer(reducer, {
    messages: [],
    isRunning: false,
    error: null,
    sessionId: null,
    usage: null,
    connectionStatus: 'idle' as const,
  });

  const abortRef = useRef<AbortController>(undefined);
  // Use a ref for sessionId so send/stop always see the latest value
  // without needing it in useCallback deps (avoids stale closure + re-creation).
  const sessionRef = useRef<string | null>(state.sessionId);
  sessionRef.current = state.sessionId;
  const contextRef = useRef<Record<string, unknown> | undefined>(undefined);

  // Abort in-flight request on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  // 切换项目时自动加载该项目的唯一会话 + 历史消息
  useEffect(() => {
    let cancelled = false;
    dispatch({ type: 'CLEAR' });
    getProjectSession(projectId).then(async (session) => {
      if (cancelled || !session) return;
      // 尝试从 SDK 存储恢复历史消息
      try {
        const raw = await getSessionMessages(session.session_id);
        if (cancelled) return;
        const messages: ChatMessage[] = raw.map((m, i) => ({
          id: `hist-${i}`,
          role: m.role as 'user' | 'assistant',
          content: m.content,
          thinking: m.thinking,
          toolCalls: [],
          toolResults: [],
          artifacts: [],
        }));
        dispatch({ type: 'LOAD_SESSION', sessionId: session.session_id, messages });
      } catch {
        // 消息加载失败，至少恢复 sessionId 以便后续发消息能 resume
        if (!cancelled) dispatch({ type: 'LOAD_SESSION', sessionId: session.session_id });
      }
    }).catch(() => {
      // 获取失败时静默处理，用户发送消息时会创建新会话
    });
    return () => { cancelled = true; };
  }, [projectId]);

  const send = useCallback(
    async (input: string, context?: Record<string, unknown>) => {
      dispatch({ type: 'SEND', text: input });
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;

      try {
        let resp: Response | undefined;
        let lastError: Error | undefined;

        for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
          if (ctrl.signal.aborted) break;

          if (attempt > 0) {
            dispatch({ type: 'RECONNECTING' });
            await new Promise<void>((resolve) => setTimeout(resolve, RETRY_DELAY_MS * attempt));
            if (ctrl.signal.aborted) break;
          }

          try {
            const r = await postChat(
              input,
              { projectId, sessionId: sessionRef.current ?? undefined, context: contextRef.current ? { ...contextRef.current, ...context } : context },
              ctrl.signal,
            );

            if (!r.ok && r.status >= 500) {
              // 5xx — eligible for retry
              lastError = new Error(`HTTP ${r.status}: ${r.statusText}`);
              continue;
            }

            if (!r.ok) {
              // 4xx or other non-5xx — don't retry
              throw new Error(`HTTP ${r.status}: ${r.statusText}`);
            }

            resp = r;
            break;
          } catch (e: unknown) {
            if (e instanceof Error && e.name === 'AbortError') {
              // User cancelled — propagate immediately, don't retry
              throw e;
            }
            lastError = e instanceof Error ? e : new Error(String(e));
            // Network error — eligible for retry, continue loop
          }
        }

        if (!resp) {
          // All retries exhausted (or aborted before getting a response)
          if (!ctrl.signal.aborted) {
            throw lastError ?? new Error('Request failed after retries');
          }
          return;
        }

        dispatch({ type: 'CONNECTED' });

        // 项目上下文（contextRef）保持不变，每次发送都带上

        // Read correlation_id from header immediately so stop() can interrupt
        // the server-side SDK process during streaming (before session event arrives).
        // The SSE 'session' event later overwrites this with the real SDK session_id
        // for subsequent resume requests.
        const correlationId = resp.headers.get('X-Session-Id');
        if (correlationId) dispatch({ type: 'SET_SESSION', id: correlationId });

        const reader = resp.body!.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split('\n\n');
          buffer = frames.pop() ?? '';

          for (const frame of frames) {
            if (!frame.startsWith('data: ')) continue;
            let event: AgentEvent;
            try {
              event = JSON.parse(frame.slice(6));
            } catch {
              continue; // skip malformed frames
            }

            switch (event.type) {
              case 'thinking':
                dispatch({ type: 'THINKING', content: event.content });
                break;
              case 'text':
                dispatch({ type: 'TEXT', content: event.content });
                break;
              case 'tool_call':
                dispatch({ type: 'TOOL_CALL', event });
                break;
              case 'tool_result':
                dispatch({ type: 'TOOL_RESULT', event });
                break;
              case 'artifact':
                dispatch({ type: 'ARTIFACT', event });
                break;
              case 'session':
                dispatch({ type: 'SET_SESSION', id: event.session_id });
                break;
              case 'usage':
                dispatch({
                  type: 'SET_USAGE',
                  final: !!event.final,
                  usage: {
                    inputTokens: event.input_tokens,
                    outputTokens: event.output_tokens,
                    costUsd: event.total_cost_usd ?? 0,
                    model: event.model ?? null,
                  },
                });
                break;
              case 'done':
                dispatch({ type: 'DONE' });
                break;
              case 'error':
                if (event.code === 'INTERRUPTED') {
                  dispatch({ type: 'DONE' });
                } else {
                  dispatch({ type: 'ERROR', message: event.message });
                }
                break;
            }
          }
        }
      } catch (e: unknown) {
        if (e instanceof Error && e.name !== 'AbortError') {
          dispatch({ type: 'ERROR', message: e.message });
        }
      } finally {
        // Ensure isRunning resets even if stream ends without done/error event
        dispatch({ type: 'DONE' });
      }
    },
    [projectId],
  );

  const stop = useCallback(async () => {
    abortRef.current?.abort();
    if (sessionRef.current) {
      await postInterrupt(sessionRef.current);
    }
    dispatch({ type: 'DONE' });
  }, []);

  const clear = useCallback(() => {
    dispatch({ type: 'CLEAR' });
  }, []);

  const setContext = useCallback((ctx: Record<string, unknown> | undefined) => {
    contextRef.current = ctx;
  }, []);

  const loadSession = useCallback((sessionId: string) => {
    dispatch({ type: 'LOAD_SESSION', sessionId });
  }, []);

  /** 切换到指定会话，加载其历史消息 */
  const switchSession = useCallback(async (targetSessionId: string) => {
    abortRef.current?.abort();
    dispatch({ type: 'CLEAR' });
    try {
      const raw = await getSessionMessages(targetSessionId);
      const messages: ChatMessage[] = raw.map((m, i) => ({
        id: `hist-${i}`,
        role: m.role as 'user' | 'assistant',
        content: m.content,
        thinking: m.thinking,
        toolCalls: [],
        toolResults: [],
        artifacts: [],
      }));
      dispatch({ type: 'LOAD_SESSION', sessionId: targetSessionId, messages });
    } catch {
      // 消息加载失败，至少恢复 sessionId 以便后续发消息能 resume
      dispatch({ type: 'LOAD_SESSION', sessionId: targetSessionId });
    }
  }, []);

  /** 新建会话：清空状态，下次发消息时后端自动创建新 session */
  const newSession = useCallback(() => {
    abortRef.current?.abort();
    dispatch({ type: 'CLEAR' });
  }, []);

  return { ...state, send, stop, clear, setContext, loadSession, switchSession, newSession };
}
