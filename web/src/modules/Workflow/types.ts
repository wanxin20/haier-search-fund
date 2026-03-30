// Re-export from the canonical API types to avoid duplication
export type {
  WorkflowInfo as WorkflowDefinition,
  WorkflowStep,
} from '../../lib/api';

import type {
  ArtifactEvent as BaseArtifactEvent,
  ToolCallEvent as BaseToolCallEvent,
  ToolResultEvent as BaseToolResultEvent,
} from '../../hooks/useAgent';

// ── Workflow 事件类型（带步骤上下文，由后端 _step_index/_step_id 注入） ──

export interface WorkflowArtifactEvent extends BaseArtifactEvent {
  _step_index: number;
  _step_id: string;
}

export interface WorkflowToolCallEvent extends BaseToolCallEvent {
  _step_index: number;
}

export interface WorkflowToolResultEvent extends BaseToolResultEvent {
  _step_index: number;
}

export interface WorkflowStepStatus {
  step_index: number;
  step_id: string;
  step_name: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'paused';
  result?: string;
  artifacts: WorkflowArtifactEvent[];
  toolCalls: WorkflowToolCallEvent[];
  toolResults: WorkflowToolResultEvent[];
  error?: string;
}

export interface WorkflowExecution {
  execution_id: string;
  workflow_id: string;
  status: 'idle' | 'running' | 'completed' | 'failed';
  steps: WorkflowStepStatus[];
  currentStepIndex: number;
}
