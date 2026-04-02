/**
 * useAgent — SSE streaming hook for Agent chat.
 *
 * Consumes events conforming to shared/schemas/agent_event.schema.json:
 *   thinking, text, tool_call, tool_result, artifact, error, session, usage, done
 */

import { useCallback, useEffect, useReducer, useRef } from 'react';
import { postChat, postInterrupt, getProjectSession, getSessionMessages } from '../lib/api';
import { readSSEStream } from '../lib/sse';
import type { AgentEvent, ChatMessage } from './agentTypes';
import { reducer, MAX_RETRIES, RETRY_DELAY_MS } from './agentReducer';

// Re-export public types so existing consumers keep working
export type { ChatMessage, TokenUsage, ToolCallEvent, ToolResultEvent, ArtifactEvent } from './agentTypes';

import type { SessionMessage } from '../lib/api';

/** 将 SDK 历史消息映射为前端 ChatMessage 格式 */
function mapHistory(raw: SessionMessage[]): ChatMessage[] {
  return raw.map((m, i) => ({
    id: `hist-${i}`,
    role: m.role as 'user' | 'assistant',
    content: m.content,
    thinking: m.thinking,
    toolCalls: [],
    toolResults: [],
    artifacts: [],
  }));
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
        dispatch({ type: 'LOAD_SESSION', sessionId: session.session_id, messages: mapHistory(raw) });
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

        await readSSEStream<AgentEvent>(resp.body!, (event) => {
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
        });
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
      dispatch({ type: 'LOAD_SESSION', sessionId: targetSessionId, messages: mapHistory(raw) });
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
