import { useReducer, useCallback, useRef } from "react";
import { readSSEStream } from "../lib/sse";
import { sendAgentChat, stopAgentTask } from "../services/agent";
import { useAuthStore } from "../stores/auth";

// ---- Event types ----

export interface AgentEvent {
  type: "text" | "thinking" | "tool_call" | "tool_result" | "done" | "error";
  content?: string;
  tool?: string;
  input?: Record<string, unknown>;
  output?: string;
  code?: string;
  message?: string;
}

// ---- State ----

interface AgentState {
  status: "idle" | "streaming" | "thinking" | "tool_calling" | "error";
  text: string;
  thinking: string;
  toolCalls: Array<{
    tool: string;
    input: Record<string, unknown>;
    output?: string;
    status: "running" | "success" | "error";
  }>;
  error: string | null;
}

type AgentAction =
  | { type: "START" }
  | { type: "TEXT"; content: string }
  | { type: "THINKING"; content: string }
  | { type: "TOOL_CALL"; tool: string; input: Record<string, unknown> }
  | { type: "TOOL_RESULT"; output: string }
  | { type: "DONE" }
  | { type: "ERROR"; message: string }
  | { type: "RESET" };

const initialState: AgentState = {
  status: "idle",
  text: "",
  thinking: "",
  toolCalls: [],
  error: null,
};

function agentReducer(state: AgentState, action: AgentAction): AgentState {
  switch (action.type) {
    case "START":
      return { ...initialState, status: "streaming" };

    case "TEXT":
      return {
        ...state,
        status: "streaming",
        text: state.text + (action.content ?? ""),
      };

    case "THINKING":
      return {
        ...state,
        status: "thinking",
        thinking: state.thinking + (action.content ?? ""),
      };

    case "TOOL_CALL":
      return {
        ...state,
        status: "tool_calling",
        toolCalls: [
          ...state.toolCalls,
          { tool: action.tool, input: action.input, status: "running" },
        ],
      };

    case "TOOL_RESULT": {
      const calls = [...state.toolCalls];
      const lastIdx = calls.length - 1;
      if (lastIdx >= 0) {
        calls[lastIdx] = {
          ...calls[lastIdx],
          output: action.output,
          status: "success",
        };
      }
      return { ...state, status: "streaming", toolCalls: calls };
    }

    case "DONE":
      return { ...state, status: "idle" };

    case "ERROR":
      return {
        ...state,
        status: "error",
        error: action.message,
      };

    case "RESET":
      return { ...initialState };

    default:
      return state;
  }
}

// ---- Hook ----

interface UseAgentOptions {
  projectId: string;
  conversationId?: string;
  context?: {
    files?: string[];
    skills?: string[];
    knowledgeBases?: string[];
  };
  onEvent?: (event: AgentEvent) => void;
  onDone?: (fullText: string) => void;
  onError?: (error: string) => void;
}

export function useAgent(options: UseAgentOptions) {
  const [state, dispatch] = useReducer(agentReducer, initialState);
  const abortRef = useRef<AbortController | null>(null);
  const token = useAuthStore((s) => s.token);

  const send = useCallback(
    async (message: string) => {
      // Abort any in-flight request
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      dispatch({ type: "START" });

      try {
        const response = await sendAgentChat(
          {
            message,
            projectId: options.projectId,
            conversationId: options.conversationId,
            context: options.context,
          },
          token ?? undefined,
          controller.signal
        );

        const stream = readSSEStream(response, controller.signal);

        for await (const sseEvent of stream) {
          if (controller.signal.aborted) break;

          let parsed: AgentEvent;
          try {
            parsed = JSON.parse(sseEvent.data) as AgentEvent;
          } catch {
            continue;
          }

          options.onEvent?.(parsed);

          switch (parsed.type) {
            case "text":
              dispatch({ type: "TEXT", content: parsed.content ?? "" });
              break;
            case "thinking":
              dispatch({ type: "THINKING", content: parsed.content ?? "" });
              break;
            case "tool_call":
              dispatch({
                type: "TOOL_CALL",
                tool: parsed.tool ?? "unknown",
                input: parsed.input ?? {},
              });
              break;
            case "tool_result":
              dispatch({ type: "TOOL_RESULT", output: parsed.output ?? "" });
              break;
            case "done":
              dispatch({ type: "DONE" });
              options.onDone?.(parsed.content ?? "");
              break;
            case "error":
              dispatch({ type: "ERROR", message: parsed.message ?? "Unknown error" });
              options.onError?.(parsed.message ?? "Unknown error");
              break;
          }
        }

        // If stream ends without explicit done event
        if (!controller.signal.aborted) {
          dispatch({ type: "DONE" });
        }
      } catch (err: unknown) {
        if ((err as Error).name === "AbortError") {
          dispatch({ type: "DONE" });
          return;
        }
        const message = err instanceof Error ? err.message : "Unknown error";
        dispatch({ type: "ERROR", message });
        options.onError?.(message);
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
        }
      }
    },
    [options, token]
  );

  const stop = useCallback(async () => {
    abortRef.current?.abort();
    abortRef.current = null;
    dispatch({ type: "DONE" });

    // Notify the agent server to stop processing
    if (options.conversationId && token) {
      try {
        await stopAgentTask(options.conversationId, token);
      } catch {
        // Best effort - agent may have already stopped
      }
    }
  }, [options.conversationId, token]);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    dispatch({ type: "RESET" });
  }, []);

  return {
    ...state,
    send,
    stop,
    reset,
    isActive: state.status !== "idle" && state.status !== "error",
  };
}
