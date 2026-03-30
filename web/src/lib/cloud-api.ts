import { authHeaders } from './api';
import { apiFetch } from './fetch-client';

async function jsonPost<T>(path: string, body: unknown): Promise<T> {
  const res = await apiFetch(path, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonGet<T>(path: string): Promise<T> {
  const res = await apiFetch(path, { headers: authHeaders() });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/** Unwrap paginated response {items: T[], total: number} → T[] */
async function jsonGetList<T>(path: string): Promise<T[]> {
  const data = await jsonGet<{ items: T[]; total: number } | T[]>(path);
  if (Array.isArray(data)) return data;
  return data.items ?? [];
}

async function jsonPut<T>(path: string, body: unknown): Promise<T> {
  const res = await apiFetch(path, {
    method: 'PUT',
    headers: authHeaders(),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonDelete<T>(path: string): Promise<T> {
  const res = await apiFetch(path, {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

// ── Auth (via haier_agent directly) ──

export interface CloudUser {
  id: string;
  username: string;
  email: string;
  display_name: string | null;
  role: string;
  status: string;
}

export async function cloudLogin(
  username: string,
  password: string,
): Promise<{ ok: boolean; user?: CloudUser; error?: string }> {
  return jsonPost('/agent/auth/login', { username, password });
}

export async function cloudLogout(): Promise<void> {
  await jsonPost('/agent/auth/logout', {});
}

export async function cloudMe(): Promise<{ ok: boolean; user: CloudUser }> {
  return jsonGet('/agent/auth/me');
}

export async function cloudAuthStatus(): Promise<{ authenticated: boolean }> {
  return jsonGet('/agent/auth/status');
}

// ── Projects (via proxy) ──

export interface Project {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  stage: string;
  settings: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  owner_id: string | null;
}

export async function getProjects(): Promise<Project[]> {
  return jsonGetList('/api/proxy/api/projects');
}

export async function getProject(id: string): Promise<Project> {
  return jsonGet(`/api/proxy/api/projects/${id}`);
}

export async function createProject(data: {
  workspace_id: string;
  name: string;
  description?: string;
}): Promise<Project> {
  return jsonPost('/api/proxy/api/projects', data);
}

export async function updateProjectStage(
  id: string,
  stage: string,
  comment?: string,
): Promise<Project> {
  return jsonPut(`/api/proxy/api/projects/${id}/stage`, {
    stage,
    ...(comment && { comment }),
  });
}

// ── Workspaces (via proxy) ──

export interface Workspace {
  id: string;
  name: string;
  description: string | null;
  owner_id: string;
  created_at: string;
}

export async function getWorkspaces(): Promise<Workspace[]> {
  return jsonGetList('/api/proxy/api/workspaces');
}

export async function createWorkspace(data: {
  name: string;
  description?: string;
}): Promise<Workspace> {
  return jsonPost('/api/proxy/api/workspaces', data);
}

// ── Workspace Members (via proxy) ──

export interface WorkspaceMember {
  user_id: string;
  username: string;
  display_name: string | null;
  role: 'owner' | 'member';
}

export async function getWorkspaceMembers(workspaceId: string): Promise<WorkspaceMember[]> {
  return jsonGetList(`/api/proxy/api/workspaces/${workspaceId}/members`);
}

export async function addWorkspaceMember(workspaceId: string, userId: string, role: 'member' | 'owner' = 'member'): Promise<WorkspaceMember> {
  return jsonPost(`/api/proxy/api/workspaces/${workspaceId}/members`, { user_id: userId, role });
}

export async function removeWorkspaceMember(workspaceId: string, userId: string): Promise<{ detail: string }> {
  return jsonDelete(`/api/proxy/api/workspaces/${workspaceId}/members/${userId}`);
}

// ── Cloud Skills (via proxy) ──

export interface CloudSkill {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  version: string;
  author_id: string;
  status: string;
  downloads: number;
  is_public: boolean;
}

export async function getCloudSkills(): Promise<CloudSkill[]> {
  return jsonGetList('/api/proxy/api/skills');
}

export async function getSkillDetail(id: string): Promise<CloudSkill> {
  return jsonGet(`/api/proxy/api/skills/${id}`);
}

export async function installSkill(skillId: string, projectId: string): Promise<unknown> {
  return jsonPost(`/api/proxy/api/skills/${skillId}/install`, { project_id: projectId });
}

// ── Client Config (via proxy) ──

export interface ClientConfig {
  announcements: Array<{ id: string; title: string; content: string }>;
  force_logout: boolean;
  skill_updates: Record<string, string>;
}

export async function getClientConfig(): Promise<ClientConfig> {
  return jsonGet('/api/proxy/api/config');
}

// ── Memory Sync (via proxy) ──

export interface CloudMemory {
  id: string;
  project_id: string;
  category: string;
  key: string;
  content: string;
  version: number;
}

// TODO: Phase 2 — add cloud memory sync (getCloudMemories) here
