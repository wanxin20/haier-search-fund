import { create } from "zustand";

export type AgentStatus = "idle" | "thinking" | "tool_calling" | "streaming" | "error";

interface AgentState {
  status: AgentStatus;
  currentTool: string | null;
  error: string | null;
  abortController: AbortController | null;
  setStatus: (status: AgentStatus) => void;
  setCurrentTool: (tool: string | null) => void;
  setError: (error: string | null) => void;
  setAbortController: (controller: AbortController | null) => void;
  reset: () => void;
}

export const useAgentStore = create<AgentState>()((set) => ({
  status: "idle",
  currentTool: null,
  error: null,
  abortController: null,
  setStatus: (status) => set({ status }),
  setCurrentTool: (currentTool) => set({ currentTool }),
  setError: (error) => set({ error, status: error ? "error" : "idle" }),
  setAbortController: (abortController) => set({ abortController }),
  reset: () =>
    set({
      status: "idle",
      currentTool: null,
      error: null,
      abortController: null,
    }),
}));
