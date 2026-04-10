import type { ChatMessage, AgentState, Action, TodoItem } from './agentTypes';
import { TODO_STATUSES } from './agentTypes';

let msgIdCounter = 0;

export const MAX_RETRIES = 2;
export const RETRY_DELAY_MS = 1000;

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

export function reducer(state: AgentState, action: Action): AgentState {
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
      if (action.event.tool === 'TodoWrite') {
        const rawTodos = action.event.input?.todos;
        if (Array.isArray(rawTodos)) {
          const todos: TodoItem[] = rawTodos.map((t: Record<string, unknown>) => ({
            id: String(t.id ?? ''),
            content: String(t.content ?? ''),
            status: (TODO_STATUSES as readonly string[]).includes(t.status as string)
              ? (t.status as TodoItem['status'])
              : 'pending',
          }));
          return { ...state, todos };
        }
        return state;
      }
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
      return { ...state, isRunning: false, connectionStatus: 'idle', statusText: '' };

    case 'ERROR':
      return { ...state, isRunning: false, error: action.message, connectionStatus: 'error', statusText: '' };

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
      return { messages: [], isRunning: false, error: null, sessionId: null, usage: null, connectionStatus: 'idle', statusText: '', todos: [] };

    case 'LOAD_SESSION':
      return { messages: action.messages ?? [], isRunning: false, error: null, sessionId: action.sessionId, usage: action.usage ?? null, connectionStatus: 'idle', statusText: '', todos: [] };

    case 'RECONNECTING':
      return { ...state, connectionStatus: 'reconnecting' };

    case 'CONNECTED':
      return { ...state, connectionStatus: 'connected' };

    case 'STATUS':
      return { ...state, statusText: action.message };

    default:
      return state;
  }
}
