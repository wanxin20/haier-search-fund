import type {
  ArtifactEvent as BaseArtifactEvent,
  ToolCallEvent as BaseToolCallEvent,
  ToolResultEvent as BaseToolResultEvent,
} from '../../hooks/useAgent';

// 后端在每个事件注入 _instruction_index / _instruction_id 供前端分段渲染
export interface InstructionArtifactEvent extends BaseArtifactEvent {
  _instruction_index: number;
  _instruction_id: string;
}

export interface InstructionToolCallEvent extends BaseToolCallEvent {
  _instruction_index: number;
  _instruction_id: string;
}

export interface InstructionToolResultEvent extends BaseToolResultEvent {
  _instruction_index: number;
  _instruction_id: string;
}

// WorkflowCanvas 通用步骤状态（复用现有看板组件）
export interface WorkflowStepStatus {
  step_index: number;
  step_id: string;
  step_name: string;
  /** 步骤对应的指令原文，供看板序号点击后展示/编辑 */
  content?: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'paused';
  result?: string;
  artifacts: InstructionArtifactEvent[];
  toolCalls: InstructionToolCallEvent[];
  toolResults: InstructionToolResultEvent[];
  error?: string;
}

export interface InstructionRunState {
  instructionId: string;
  content: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  output: string;
  artifacts: InstructionArtifactEvent[];
  toolCalls: InstructionToolCallEvent[];
  toolResults: InstructionToolResultEvent[];
  durationMs: number;
  error?: string;
}
