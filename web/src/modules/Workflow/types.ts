export interface WorkflowStep {
  id: string;
  name: string;
  type: 'agent' | 'tool' | 'human_review';
  config: Record<string, unknown>;
}

export interface WorkflowDefinition {
  id: string;
  name: string;
  description: string;
  category: string;
  steps: WorkflowStep[];
  created_at: string;
}

export interface WorkflowExecution {
  id: string;
  workflow_id: string;
  status: 'running' | 'completed' | 'failed' | 'paused';
  current_step: string;
  started_at: string;
  results: Record<string, unknown>[];
}
