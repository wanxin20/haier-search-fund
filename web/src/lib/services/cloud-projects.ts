// ── Projects ──

import { jsonGet, jsonGetList, jsonPost, jsonPatch, jsonPut, jsonDelete } from '../cloud-api';

export interface Project {
  id: string;
  name: string;
  description: string | null;
  stage: string;
  priority: string;
  settings: Record<string, unknown>;
  owner_id: string | null;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectMember {
  user_id: string;
  username: string;
  display_name: string | null;
  role: string;
  joined_at: string | null;
}

export async function getProjects(): Promise<Project[]> {
  return jsonGetList('/api/projects');
}

export async function getProject(id: string): Promise<Project> {
  return jsonGet(`/api/projects/${id}`);
}

export async function createProject(data: {
  name: string;
  description?: string;
}): Promise<Project> {
  return jsonPost('/api/projects', data);
}

export async function updateProject(id: string, data: {
  name?: string;
  description?: string;
  settings?: Record<string, unknown>;
  priority?: string;
}): Promise<Project> {
  return jsonPatch(`/api/projects/${id}`, data);
}

export async function deleteProject(id: string): Promise<{ detail: string }> {
  return jsonDelete(`/api/projects/${id}`);
}

export async function updateProjectStage(
  id: string,
  stage: string,
  comment?: string,
): Promise<Project> {
  return jsonPut(`/api/projects/${id}/stage`, {
    stage,
    ...(comment && { comment }),
  });
}

// ── 项目成员 ──

export async function getProjectMembers(projectId: string): Promise<ProjectMember[]> {
  const data = await jsonGet<{ items: ProjectMember[]; total: number }>(`/api/projects/${projectId}/members`);
  return data.items;
}

export async function addProjectMember(projectId: string, userId: string): Promise<ProjectMember> {
  return jsonPost(`/api/projects/${projectId}/members`, { user_id: userId });
}

export async function removeProjectMember(projectId: string, userId: string): Promise<{ detail: string }> {
  return jsonDelete(`/api/projects/${projectId}/members/${userId}`);
}

// ── 时间线 ──

export interface ProjectTimelineEvent {
  action: string;
  detail: { current: string | null; target: string | null; allowed: string[] | null };
  created_at: string | null;
  user_id: string | null;
}

export async function getProjectTimeline(id: string): Promise<{ project_id: string; events: ProjectTimelineEvent[] }> {
  return jsonGet(`/api/projects/${id}/timeline`);
}
