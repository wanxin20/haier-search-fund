// ── Workflows (云端直连) ──
// 工作流归属由"项目"改为"用户"，列表对所有登录用户可见，编辑/删除仅创建者或 admin。

import { jsonGet, jsonGetList, jsonPost, jsonPut, jsonDelete } from '../cloud-api';

/** 云端工作流列表项（不含 steps） */
export interface CloudWorkflow {
  id: string;
  user_id: string | null;
  user_name: string | null;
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

/** 工作流指令（"step"字段名保留以兼容 JSONB 存储） */
export interface WorkflowInstruction {
  id?: string;
  order: number;
  content: string;
  note?: string;
  requires_attachment?: boolean;
}

/** 工作流变量元信息（运行前填表用） */
export interface WorkflowVariable {
  key: string;
  question: string;
  default?: string | null;
  hint?: string | null;
}

/** 云端工作流详情（含指令列表 + 变量） */
export interface CloudWorkflowDetail extends CloudWorkflow {
  trigger_config: { cron?: string; event_type?: string } | null;
  steps: WorkflowInstruction[] | null;
  variables: WorkflowVariable[] | null;
}

/** 获取全部工作流（所有登录用户可见，后端按 created_at 倒序返回） */
export async function getCloudWorkflows(): Promise<CloudWorkflow[]> {
  return jsonGetList('/api/workflows');
}

/** 获取工作流详情（含 steps） */
export async function getCloudWorkflow(workflowId: string): Promise<CloudWorkflowDetail> {
  return jsonGet(`/api/workflows/${workflowId}`);
}

/** 创建工作流（自动归属当前登录用户） */
export async function createCloudWorkflow(data: {
  name: string;
  description?: string;
  steps: WorkflowInstruction[];
  variables?: WorkflowVariable[];
  source_session_id?: string;
  source_project_id?: string;
}): Promise<CloudWorkflow> {
  return jsonPost('/api/workflows', {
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
    variables: data.variables?.map(v => ({
      key: v.key,
      question: v.question,
      default: v.default ?? null,
      hint: v.hint ?? null,
    })) ?? null,
    source_session_id: data.source_session_id ?? null,
    source_project_id: data.source_project_id ?? null,
  });
}

/** 更新工作流（仅创建者或 admin） */
export async function updateCloudWorkflow(workflowId: string, data: {
  name?: string;
  description?: string;
  steps?: WorkflowInstruction[];
  status?: string;
}): Promise<CloudWorkflow> {
  return jsonPut(`/api/workflows/${workflowId}`, data);
}

/** 删除工作流（仅创建者或 admin） */
export async function deleteCloudWorkflow(workflowId: string): Promise<void> {
  await jsonDelete(`/api/workflows/${workflowId}`);
}
