import { create } from "zustand";

export interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  artifacts?: Artifact[];
  toolCalls?: ToolCall[];
  thinking?: string;
}

export interface Artifact {
  type: "markdown" | "echarts" | "mermaid" | "pdf" | "code" | "table";
  title?: string;
  content: string;
  language?: string;
}

export interface ToolCall {
  name: string;
  input: Record<string, unknown>;
  output?: string;
  status: "pending" | "running" | "success" | "error";
}

interface ChatState {
  messages: Message[];
  isStreaming: boolean;
  streamingContent: string;
  streamingThinking: string;
  addMessage: (message: Message) => void;
  updateLastAssistant: (content: string) => void;
  setStreaming: (streaming: boolean) => void;
  setStreamingContent: (content: string) => void;
  setStreamingThinking: (thinking: string) => void;
  clearMessages: () => void;
  appendToStreamingContent: (chunk: string) => void;
}

export const useChatStore = create<ChatState>()((set) => ({
  messages: [],
  isStreaming: false,
  streamingContent: "",
  streamingThinking: "",
  addMessage: (message) =>
    set((state) => ({ messages: [...state.messages, message] })),
  updateLastAssistant: (content) =>
    set((state) => {
      const msgs = [...state.messages];
      const lastIdx = msgs.findLastIndex((m) => m.role === "assistant");
      if (lastIdx >= 0) {
        msgs[lastIdx] = { ...msgs[lastIdx], content };
      }
      return { messages: msgs };
    }),
  setStreaming: (isStreaming) => set({ isStreaming }),
  setStreamingContent: (streamingContent) => set({ streamingContent }),
  setStreamingThinking: (streamingThinking) => set({ streamingThinking }),
  clearMessages: () => set({ messages: [], streamingContent: "", streamingThinking: "" }),
  appendToStreamingContent: (chunk) =>
    set((state) => ({ streamingContent: state.streamingContent + chunk })),
}));
