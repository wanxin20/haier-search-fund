/**
 * Local Agent API client.
 *
 * The FastAPI backend at localhost:8765 injects a Bearer token into
 * index.html via `window.__AGENT_TOKEN__`. All requests use this token.
 */

import { apiFetch } from './fetch-client';

declare global {
  interface Window {
    __AGENT_TOKEN__?: string;
  }
}

function getToken(): string {
  return window.__AGENT_TOKEN__ ?? '';
}

function baseUrl(): string {
  return '';
}

function authHeader(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function authHeaders(): Record<string, string> {
  return { 'Content-Type': 'application/json', ...authHeader() };
}

async function jsonGet<T>(path: string, params?: Record<string, string>): Promise<T> {
  const url = new URL(path, window.location.origin);
  if (params) Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
  const res = await apiFetch(url.toString(), { headers: authHeaders() });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonPut<T>(path: string, body: unknown): Promise<T> {
  const res = await apiFetch(`${baseUrl()}${path}`, {
    method: 'PUT',
    headers: authHeaders(),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

// ── Chat ──

export async function postChat(
  message: string,
  opts: { projectId?: string; sessionId?: string; userId?: string; model?: string; context?: Record<string, unknown> } = {},
  signal?: AbortSignal,
): Promise<Response> {
  // Uses raw fetch (not apiFetch) because the caller supplies its own AbortController
  // for SSE streaming and manages its own timeout/abort lifecycle.
  return fetch(`${baseUrl()}/agent/chat`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      message,
      project_id: opts.projectId ?? 'default',
      session_id: opts.sessionId ?? null,
      user_id: opts.userId ?? '',
      model: opts.model ?? null,
      context: opts.context ?? null,
    }),
    signal,
  });
}

export async function postInterrupt(sessionId: string): Promise<void> {
  await apiFetch(`${baseUrl()}/agent/interrupt`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({ session_id: sessionId }),
  });
}

// ── Health ──

export interface HealthData {
  status: string;
  version: string;
  uptime_seconds: number;
  memory_mb: number;
  cpu_percent: number;
  server_url?: string;
}

export async function getHealth(): Promise<HealthData> {
  return jsonGet('/health');
}

// ── Files ──

export interface FileInfo {
  name: string;
  path: string;
  size: number;
  is_dir: boolean;
  modified: number;
}

export async function getFiles(path: string = ''): Promise<FileInfo[]> {
  return jsonGet('/agent/files', path ? { path } : undefined);
}

export async function readFile(path: string): Promise<{ path: string; content: string }> {
  return jsonGet('/agent/files/read', { path });
}

/** 获取文件原始二进制内容（用于 docx-preview 等前端渲染库） */
export async function fetchFileBlob(path: string): Promise<ArrayBuffer> {
  const url = new URL('/agent/files/raw', window.location.origin);
  url.searchParams.set('path', path);
  const res = await apiFetch(url.toString(), { headers: authHeader(), timeoutMs: 60_000 });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.arrayBuffer();
}

export async function uploadFile(file: File, dest: string = ''): Promise<{ ok: boolean; path: string; size: number }> {
  const form = new FormData();
  form.append('file', file);
  const url = new URL('/agent/files/upload', window.location.origin);
  if (dest) url.searchParams.set('dest', dest);
  const res = await apiFetch(url.toString(), {
    method: 'POST',
    headers: authHeader(),
    body: form,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export function uploadFileWithProgress(
  file: File,
  dest: string,
  onProgress: (pct: number) => void,
): Promise<{ ok: boolean; path: string; size: number }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const url = new URL('/agent/files/upload', window.location.origin);
    if (dest) url.searchParams.set('dest', dest);
    xhr.open('POST', url.toString());

    const token = getToken();
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        reject(new Error(`Upload failed: ${xhr.status}`));
      }
    };
    xhr.onerror = () => reject(new Error('Upload network error'));

    const form = new FormData();
    form.append('file', file);
    xhr.send(form);
  });
}

export async function indexFile(path: string): Promise<{ ok: boolean; path: string; chunks: number }> {
  const url = new URL('/agent/files/index', window.location.origin);
  url.searchParams.set('path', path);
  const res = await apiFetch(url.toString(), {
    method: 'POST',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export async function deleteFile(path: string): Promise<void> {
  const url = new URL('/agent/files', window.location.origin);
  url.searchParams.set('path', path);
  const res = await apiFetch(url.toString(), {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
}


// ── Skills ──

export interface SkillInfo {
  name: string;
  version: string;
  description: string;
  type: 'skill';
  enabled: boolean;
}

export async function getSkills(): Promise<SkillInfo[]> {
  return jsonGet('/agent/skills');
}

/** 上传技能 zip 包到本地 agent（从云端安装时使用） */
export async function installSkillLocal(skillId: string): Promise<{ ok: boolean; name: string; message: string }> {
  const { downloadSkillZip } = await import('./cloud-api');
  const blob = await downloadSkillZip(skillId);
  const form = new FormData();
  form.append('file', blob, `${skillId}.zip`);
  const res = await apiFetch('/agent/skills/install', {
    method: 'POST',
    headers: authHeader(),
    body: form,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/** 本地安装技能 — 直接写入 ~/.claude/skills/{slug}/SKILL.md，无需打包 */
export async function createSkillDirect(
  slug: string,
  skillMdContent: string,
): Promise<{ ok: boolean; name: string; message: string }> {
  const res = await apiFetch(`${baseUrl()}/agent/skills/create`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({ slug, content: skillMdContent }),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

// ── Workflows ──

export interface WorkflowStep {
  id: string;
  name: string;
  type: 'agent' | 'tool' | 'human_review';
  config: Record<string, unknown>;
}

export interface WorkflowInfo {
  id: string;
  name: string;
  description: string;
  category: string;
  steps: WorkflowStep[];
}

export async function getWorkflows(): Promise<WorkflowInfo[]> {
  return jsonGet('/agent/workflows');
}

export async function getWorkflow(id: string): Promise<WorkflowInfo> {
  return jsonGet(`/agent/workflows/${id}`);
}

export async function executeWorkflow(
  workflowId: string,
  userInput: string,
  opts: { projectId?: string; model?: string } = {},
  signal?: AbortSignal,
): Promise<Response> {
  return fetch('/agent/workflows/execute', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      workflow_id: workflowId,
      user_input: userInput,
      project_id: opts.projectId ?? 'default',
      model: opts.model ?? null,
    }),
    signal,
  });
}

// ── Sessions ──

export interface SessionUsage {
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  model: string;
}

export interface SessionInfo {
  session_id: string;
  project_id: string;
  title: string;
  created_at: string;
  usage?: SessionUsage | null;
}

/**
 * 获取项目的最近会话（按 created_at DESC 取第一条）。
 * 返回 null 表示该项目还没有会话。
 */
export async function getProjectSession(projectId: string, userId: string = ''): Promise<SessionInfo | null> {
  const params: Record<string, string> = { project_id: projectId };
  if (userId) params.user_id = userId;
  return jsonGet('/agent/sessions/current', params);
}

/** 获取项目的所有会话列表（按创建时间降序） */
export async function listProjectSessions(projectId: string, userId: string = ''): Promise<SessionInfo[]> {
  const params: Record<string, string> = { project_id: projectId };
  if (userId) params.user_id = userId;
  return jsonGet('/agent/sessions', params);
}

/** 删除会话 */
export async function deleteSession(sessionId: string, userId: string = ''): Promise<void> {
  const url = new URL(`${baseUrl()}/agent/sessions`, window.location.origin);
  url.searchParams.set('session_id', sessionId);
  if (userId) url.searchParams.set('user_id', userId);
  await apiFetch(url.toString(), {
    method: 'DELETE',
    headers: authHeaders(),
  });
}

/** 重命名会话 */
export async function renameSession(sessionId: string, title: string, userId: string = ''): Promise<void> {
  const url = new URL(`${baseUrl()}/agent/sessions/${encodeURIComponent(sessionId)}`, window.location.origin);
  if (userId) url.searchParams.set('user_id', userId);
  await apiFetch(url.toString(), {
    method: 'PATCH',
    headers: authHeaders(),
    body: JSON.stringify({ title }),
  });
}

/** 会话历史消息（精简格式） */
export interface SessionMessage {
  role: 'user' | 'assistant';
  content: string;
  thinking?: string;
}

/** 获取某个会话的历史消息 */
export async function getSessionMessages(sessionId: string, userId: string = ''): Promise<SessionMessage[]> {
  return jsonGet(`/agent/sessions/${sessionId}/messages`, userId ? { user_id: userId } : undefined);
}

// ── Settings ──

export interface AgentSettings {
  anthropic_api_key: string;
  anthropic_base_url: string;
  default_model: string;
  server_url: string;
  port: number;
  sdk_max_turns: number;
  chunk_size: number;
  chunk_overlap: number;
  max_file_size_mb: number;
  log_level: string;
  dev: boolean;
}

export async function getAgentSettings(): Promise<AgentSettings> {
  return jsonGet('/agent/settings');
}

export async function updateAgentSettings(data: Partial<AgentSettings>): Promise<AgentSettings> {
  return jsonPut('/agent/settings', data);
}

// ── File Parsing ──

export async function parseFile(path: string): Promise<{ path: string; content: string; truncated: boolean }> {
  const url = new URL('/agent/files/parse', window.location.origin);
  url.searchParams.set('path', path);
  const res = await apiFetch(url.toString(), {
    method: 'POST',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}
