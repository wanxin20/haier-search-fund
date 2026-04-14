/**
 * Agent event types and state definitions.
 *
 * Event types match shared/schemas/agent_event.schema.json:
 *   thinking, text, tool_call, tool_result, artifact, error, session, usage, done
 */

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
  artifact_type: 'echarts' | 'mermaid' | 'mindmap' | 'table' | 'file';
  data: Record<string, unknown>;
}

export const ARTIFACT_LABELS: Record<string, string> = {
  echarts: '图表',
  mermaid: '流程图',
  mindmap: '思维导图',
  table: '表格',
  file: '文件',
};

export interface ErrorEvent {
  type: 'error';
  message: string;
  code: string;
}

export interface SessionEvent {
  type: 'session';
  session_id: string;
  /** 后端检测到 resume 失败（CLI 找不到老会话 JSONL），已自动创建新会话 */
  resume_failed?: boolean;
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

export interface StatusEvent {
  type: 'status';
  message: string;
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
  | DoneEvent
  | StatusEvent;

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

// ── TodoWrite ──

export const TODO_STATUSES = ['pending', 'in_progress', 'completed'] as const;
export type TodoStatus = (typeof TODO_STATUSES)[number];

export interface TodoItem {
  id: string;
  content: string;
  status: TodoStatus;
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

export interface AgentState {
  messages: ChatMessage[];
  isRunning: boolean;
  error: string | null;
  sessionId: string | null;
  usage: TokenUsage | null;
  connectionStatus: 'idle' | 'connected' | 'reconnecting' | 'error';
  /** 后端预处理状态文本（如"正在读取文件..."），空串表示无状态 */
  statusText: string;
  /** TodoWrite 全量任务清单（每次调用全量覆盖） */
  todos: TodoItem[];
}

export type Action =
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
  | { type: 'LOAD_SESSION'; sessionId: string; messages?: ChatMessage[]; usage?: TokenUsage | null }
  | { type: 'RECONNECTING' }
  | { type: 'CONNECTED' }
  | { type: 'STATUS'; message: string };
