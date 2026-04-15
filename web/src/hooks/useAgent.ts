/**
 * useAgent — SSE streaming hook for Agent chat.
 *
 * Consumes events conforming to shared/schemas/agent_event.schema.json:
 *   thinking, text, tool_call, tool_result, artifact, error, session, usage, done
 */

import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import { postChat, postInterrupt, getProjectSession, getSessionMessages, getAgentSettings } from '../lib/api';
import type { SessionMessage, SessionUsage } from '../lib/api';
import { readSSEStream } from '../lib/sse';
import type { AgentEvent, ChatMessage, TokenUsage } from './agentTypes';
import { reducer, MAX_RETRIES, RETRY_DELAY_MS } from './agentReducer';

// Re-export public types so existing consumers keep working
export type { ChatMessage, TokenUsage, ToolCallEvent, ToolResultEvent, ArtifactEvent } from './agentTypes';
export { ARTIFACT_LABELS } from './agentTypes';

/** 将 API 的 SessionUsage（snake_case）转为前端 TokenUsage（camelCase） */
function mapUsage(u?: SessionUsage | null): TokenUsage | null {
  if (!u) return null;
  return {
    inputTokens: u.input_tokens,
    outputTokens: u.output_tokens,
    costUsd: u.cost_usd,
    model: u.model || null,
  };
}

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

// ── 会话 ID 持久化（刷新页面保持当前会话）──

const SESSION_KEY_PREFIX = 'activeSessionId:';

function getSavedSessionId(projectId: string): string | null {
  try { return localStorage.getItem(SESSION_KEY_PREFIX + projectId); }
  catch { return null; }
}

function saveSessionId(projectId: string, sessionId: string | null) {
  try {
    if (sessionId) localStorage.setItem(SESSION_KEY_PREFIX + projectId, sessionId);
    else localStorage.removeItem(SESSION_KEY_PREFIX + projectId);
  } catch { /* quota exceeded or private mode */ }
}

// ── Hook ──

export function useAgent(projectId: string = 'default', userId: string = '') {
  const [state, dispatch] = useReducer(reducer, {
    messages: [],
    isRunning: false,
    error: null,
    sessionId: null,
    usage: null,
    connectionStatus: 'idle' as const,
    statusText: '',
    todos: [],
  });
  // configuredModel 是 hook 生命周期常量（/agent/settings 的 default_model），
  // 不随会话切换变化，独立于 reducer state。
  const [configuredModel, setConfiguredModel] = useState<string | null>(null);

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

  // 挂载时拉一次后端配置的默认模型，作为 usage.model 尚未到达前的兜底显示
  useEffect(() => {
    let cancelled = false;
    getAgentSettings()
      .then((s) => { if (!cancelled) setConfiguredModel(s.default_model || null); })
      .catch(() => { /* 静默失败：usage 事件仍可兜底 */ });
    return () => { cancelled = true; };
  }, []);

  // 切换项目/用户时自动加载会话：优先恢复 localStorage 记住的会话，回退到后端最新会话
  useEffect(() => {
    let cancelled = false;
    dispatch({ type: 'CLEAR' });

    (async () => {
      // 先查后端获取最新会话（带 usage），再决定加载哪个
      const session = await getProjectSession(projectId, userId).catch(() => null);
      if (cancelled) return;

      // 确定目标 session：优先 localStorage 记住的，回退到后端最新
      const savedId = getSavedSessionId(projectId);
      const targetId = savedId || session?.session_id;
      if (!targetId) return;

      // usage 优先从后端获取（当目标恰好是最新会话时可用）
      const restoredUsage = targetId === session?.session_id ? mapUsage(session?.usage) : null;

      try {
        const raw = await getSessionMessages(targetId, userId);
        if (cancelled) return;
        dispatch({ type: 'LOAD_SESSION', sessionId: targetId, messages: mapHistory(raw), usage: restoredUsage });
        saveSessionId(projectId, targetId);
      } catch {
        if (cancelled) return;
        // savedId 失效（会话已删除），回退到后端最新会话
        if (savedId && session && savedId !== session.session_id) {
          try {
            const raw = await getSessionMessages(session.session_id, userId);
            if (cancelled) return;
            dispatch({ type: 'LOAD_SESSION', sessionId: session.session_id, messages: mapHistory(raw), usage: mapUsage(session.usage) });
            saveSessionId(projectId, session.session_id);
          } catch {
            if (!cancelled) {
              dispatch({ type: 'LOAD_SESSION', sessionId: session.session_id, usage: mapUsage(session.usage) });
              saveSessionId(projectId, session.session_id);
            }
          }
        }
      }
    })();

    return () => { cancelled = true; };
  }, [projectId, userId]);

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
              { projectId, sessionId: sessionRef.current ?? undefined, userId, context: contextRef.current ? { ...contextRef.current, ...context } : context },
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
              saveSessionId(projectId, event.session_id);
              if (event.resume_failed) {
                dispatch({
                  type: 'TEXT',
                  content: '\n\n> ⚠️ 原会话记录已丢失，已自动创建新会话。\n\n',
                });
              }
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
            case 'status':
              dispatch({ type: 'STATUS', message: event.message });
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
    [projectId, userId],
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

  /** 切换到指定会话，加载其历史消息。可选传入 usage 恢复上下文面板数据。
   *  加载期间保留旧对话 UI，就绪后通过单次 LOAD_SESSION 原子替换 —— 避免闪现空"新对话"。
   */
  const switchSession = useCallback(async (targetSessionId: string, sessionUsage?: SessionUsage | null) => {
    abortRef.current?.abort();
    saveSessionId(projectId, targetSessionId);
    const restoredUsage = mapUsage(sessionUsage);
    try {
      const raw = await getSessionMessages(targetSessionId, userId);
      dispatch({ type: 'LOAD_SESSION', sessionId: targetSessionId, messages: mapHistory(raw), usage: restoredUsage });
    } catch {
      // 消息加载失败，至少恢复 sessionId + usage
      dispatch({ type: 'LOAD_SESSION', sessionId: targetSessionId, usage: restoredUsage });
    }
  }, [projectId, userId]);

  /** 新建会话：清空状态，下次发消息时后端自动创建新 session */
  const newSession = useCallback(() => {
    abortRef.current?.abort();
    saveSessionId(projectId, null);
    dispatch({ type: 'CLEAR' });
  }, [projectId]);

  return { ...state, configuredModel, send, stop, clear, setContext, loadSession, switchSession, newSession };
}
