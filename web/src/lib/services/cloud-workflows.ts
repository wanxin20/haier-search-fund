// ── Workflows (云端直连) ──

import { jsonGet, jsonGetList, jsonPost, jsonPut, jsonDelete } from '../cloud-api';

/** 云端工作流列表项（不含 steps） */
export interface CloudWorkflow {
  id: string;
  project_id: string;
  name: string;
  description: string | null;
  trigger_type: string;
  status: string;
  run_count: number;
  last_run_at: string | null;
  created_at: string | null;
  source_session_id: string | null;
  source_project_id: string | null;
}

/** 工作流指令（"step"字段名保留以兼容存储） */
export interface WorkflowInstruction {
  id?: string;
  order: number;
  content: string;
  note?: string;
  requires_attachment?: boolean;
}

/** 云端工作流详情（含指令列表） */
export interface CloudWorkflowDetail extends CloudWorkflow {
  trigger_config: { cron?: string; event_type?: string } | null;
  steps: WorkflowInstruction[] | null;
}

/** 获取工作流列表（可选按项目筛选） */
export async function getCloudWorkflows(projectId?: string): Promise<CloudWorkflow[]> {
  const params = projectId ? `?project_id=${projectId}` : '';
  return jsonGetList(`/api/workflows${params}`);
}

/** 获取工作流详情（含 steps） */
export async function getCloudWorkflow(workflowId: string): Promise<CloudWorkflowDetail> {
  return jsonGet(`/api/workflows/${workflowId}`);
}

/** 创建工作流（从对话提炼） */
export async function createCloudWorkflow(data: {
  project_id: string;
  name: string;
  description?: string;
  steps: WorkflowInstruction[];
  source_session_id?: string;
  source_project_id?: string;
}): Promise<CloudWorkflow> {
  return jsonPost('/api/workflows', {
    project_id: data.project_id,
    name: data.name,
    description: data.description ?? null,
    trigger_type: 'manual',
    steps: data.steps.map(s => ({
      id: s.id,
      order: s.order,
      content: s.content,
      note: s.note ?? null,
      requires_attachment: s.requires_attachment ?? false,
    })),
    source_session_id: data.source_session_id ?? null,
    source_project_id: data.source_project_id ?? null,
  });
}

/** 更新工作流 */
export async function updateCloudWorkflow(workflowId: string, data: {
  name?: string;
  description?: string;
  steps?: WorkflowInstruction[];
  status?: string;
}): Promise<CloudWorkflow> {
  return jsonPut(`/api/workflows/${workflowId}`, data);
}

/** 删除工作流 */
export async function deleteCloudWorkflow(workflowId: string): Promise<void> {
  await jsonDelete(`/api/workflows/${workflowId}`);
}
