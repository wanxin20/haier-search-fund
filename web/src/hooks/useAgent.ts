/**
 * useAgent — SSE streaming hook for Agent chat.
 *
 * Consumes events conforming to shared/schemas/agent_event.schema.json:
 *   thinking, text, tool_call, tool_result, artifact, error, done
 */

import { useCallback, useEffect, useReducer, useRef } from 'react';
import { postChat, postInterrupt } from '../lib/api';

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
  | DoneEvent;

// ── Chat message model ──

export interface ChatMessage {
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

interface AgentState {
  messages: ChatMessage[];
  isRunning: boolean;
  error: string | null;
  sessionId: string | null;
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
  | { type: 'CLEAR' };

function ensureAssistant(msgs: ChatMessage[]): ChatMessage[] {
  const last = msgs[msgs.length - 1];
  if (last && last.role === 'assistant') return msgs;
  return [
    ...msgs,
    { role: 'assistant', content: '', toolCalls: [], toolResults: [], artifacts: [] },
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
          { role: 'user', content: action.text },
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
      return { ...state, isRunning: false };

    case 'ERROR':
      return { ...state, isRunning: false, error: action.message };

    case 'SET_SESSION':
      return { ...state, sessionId: action.id };

    case 'CLEAR':
      return { messages: [], isRunning: false, error: null, sessionId: null };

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
  });

  const abortRef = useRef<AbortController>();
  // Use a ref for sessionId so send/stop always see the latest value
  // without needing it in useCallback deps (avoids stale closure + re-creation).
  const sessionRef = useRef<string | null>(state.sessionId);
  sessionRef.current = state.sessionId;

  // Abort in-flight request on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const send = useCallback(
    async (input: string) => {
      dispatch({ type: 'SEND', text: input });
      const ctrl = new AbortController();
      abortRef.current = ctrl;

      try {
        const resp = await postChat(
          input,
          { projectId, sessionId: sessionRef.current ?? undefined },
          ctrl.signal,
        );

        if (!resp.ok) {
          throw new Error(`HTTP ${resp.status}: ${resp.statusText}`);
        }

        // Capture session ID from response header
        const sid = resp.headers.get('X-Session-Id');
        if (sid) dispatch({ type: 'SET_SESSION', id: sid });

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
              case 'done':
                dispatch({ type: 'DONE' });
                break;
              case 'error':
                dispatch({ type: 'ERROR', message: event.message });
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

  return { ...state, send, stop, clear };
}
