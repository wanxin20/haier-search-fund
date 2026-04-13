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
}

/** 云端工作流节点（含节点级 Agent 配置） */
export interface CloudWorkflowStep {
  id?: string;
  name: string;
  action: string;
  params: Record<string, string> | null;
  system_prompt?: string;
  model?: string;
  tools?: string[];
  mcp_servers?: string[];
  skills?: string[];
  max_turns?: number;
}

/** 云端工作流详情（含 steps） */
export interface CloudWorkflowDetail extends CloudWorkflow {
  trigger_config: { cron?: string; event_type?: string } | null;
  steps: CloudWorkflowStep[] | null;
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

/** 创建工作流 */
export async function createCloudWorkflow(data: {
  project_id: string;
  name: string;
  description?: string;
  steps?: CloudWorkflowStep[];
}): Promise<CloudWorkflow> {
  return jsonPost('/api/workflows', {
    project_id: data.project_id,
    name: data.name,
    description: data.description ?? null,
    trigger_type: 'manual',
    steps: data.steps?.map(s => ({
      id: s.id,
      name: s.name,
      action: s.action,
      params: s.params,
      system_prompt: s.system_prompt,
      model: s.model,
      tools: s.tools,
      mcp_servers: s.mcp_servers,
      skills: s.skills,
      max_turns: s.max_turns,
    })) ?? null,
  });
}

/** 更新工作流 */
export async function updateCloudWorkflow(workflowId: string, data: {
  name?: string;
  description?: string;
  steps?: CloudWorkflowStep[];
  status?: string;
}): Promise<CloudWorkflow> {
  return jsonPut(`/api/workflows/${workflowId}`, data);
}

/** 删除工作流 */
export async function deleteCloudWorkflow(workflowId: string): Promise<void> {
  await jsonDelete(`/api/workflows/${workflowId}`);
}
