// Re-export from the canonical API types to avoid duplication
export type {
  WorkflowInfo as WorkflowDefinition,
  WorkflowStep,
} from '../../lib/api';

export interface WorkflowStepStatus {
  step_index: number;
  step_id: string;
  step_name: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'paused';
  result?: string;
  error?: string;
}

export interface WorkflowExecution {
  execution_id: string;
  workflow_id: string;
  status: 'idle' | 'running' | 'completed' | 'failed';
  steps: WorkflowStepStatus[];
  currentStepIndex: number;
}
