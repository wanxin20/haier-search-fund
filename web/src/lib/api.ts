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

async function jsonPost<T>(path: string, body: unknown): Promise<T> {
  const res = await apiFetch(`${baseUrl()}${path}`, {
    method: 'POST',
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

export async function getFiles(projectId: string, path: string = ''): Promise<FileInfo[]> {
  const params: Record<string, string> = { project_id: projectId };
  if (path) params.path = path;
  return jsonGet('/agent/files', params);
}

export async function readFile(projectId: string, path: string): Promise<{ path: string; content: string }> {
  return jsonGet('/agent/files/read', { project_id: projectId, path });
}

/** 获取文件原始二进制内容（用于 docx-preview 等前端渲染库） */
export async function fetchFileBlob(projectId: string, path: string): Promise<ArrayBuffer> {
  const url = new URL('/agent/files/raw', window.location.origin);
  url.searchParams.set('project_id', projectId);
  url.searchParams.set('path', path);
  const res = await apiFetch(url.toString(), { headers: authHeader(), timeoutMs: 60_000 });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.arrayBuffer();
}

export async function openFolder(projectId: string, path: string = ''): Promise<void> {
  const url = new URL('/agent/files/open-folder', window.location.origin);
  url.searchParams.set('project_id', projectId);
  if (path) url.searchParams.set('path', path);
  const res = await apiFetch(url.toString(), { method: 'POST', headers: authHeaders() });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
}

export async function deleteFile(projectId: string, path: string): Promise<void> {
  const url = new URL('/agent/files', window.location.origin);
  url.searchParams.set('project_id', projectId);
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
  slug?: string;
  version: string;
  description: string;
  type: 'skill';
  enabled: boolean;
}

export interface SkillOpResult {
  ok: boolean;
  name: string;
  message: string;
}

export interface SkillContentResult {
  slug: string;
  content: string;
  exists: boolean;
}

export interface SkillFileContent {
  slug: string;
  path: string;
  content: string;
  exists: boolean;
  is_text: boolean;
  size: number;
  truncated: boolean;
}

export async function getSkills(): Promise<SkillInfo[]> {
  return jsonGet('/agent/skills');
}

/** 读取本地已安装技能的 SKILL.md 全文 */
export async function getLocalSkillContent(
  slug: string,
): Promise<SkillContentResult> {
  return jsonGet(`/agent/skills/${encodeURIComponent(slug)}/content`);
}

/** 上传技能 zip 包到本地 agent（从云端安装时使用） */
export async function installSkillLocal(skillId: string): Promise<SkillOpResult> {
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
): Promise<SkillOpResult> {
  return jsonPost('/agent/skills/create', { slug, content: skillMdContent });
}

/** 读取本地技能目录下的附件文件（脚本/引用/资源等）。 */
export async function getLocalSkillFile(
  slug: string,
  path: string,
): Promise<SkillFileContent> {
  return jsonGet(
    `/agent/skills/${encodeURIComponent(slug)}/file`,
    { path },
  );
}

/** 保存本地技能目录下的附件文件内容。 */
export async function saveLocalSkillFile(
  slug: string,
  path: string,
  content: string,
): Promise<SkillOpResult> {
  return jsonPost(
    `/agent/skills/${encodeURIComponent(slug)}/file`,
    { path, content },
  );
}

// ── Workflows (指令录制/重放模式) ──

export interface ExtractedInstruction {
  id: string;
  order: number;
  content: string;
  note?: string | null;
  requires_attachment?: boolean;
}

export interface ExtractedVariable {
  key: string;
  question: string;
  default?: string | null;
  hint?: string | null;
}

/** 从对话提炼指令序列 + 参数化变量 */
export async function extractInstructionsFromSession(
  sessionId: string,
  userId: string = '',
): Promise<{
  session_id: string;
  instructions: ExtractedInstruction[];
  variables: ExtractedVariable[];
}> {
  const params = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
  const res = await apiFetch(`/agent/sessions/${sessionId}/extract-instructions${params}`, {
    method: 'POST',
    headers: authHeaders(),
    timeoutMs: 120_000,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/** 重放工作流指令序列 */
export async function replayWorkflow(
  opts: {
    instructions: ExtractedInstruction[];
    variables?: Record<string, string>;
    projectId?: string;
    userId?: string;
    model?: string;
  },
  signal?: AbortSignal,
): Promise<Response> {
  return fetch('/agent/workflows/replay', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      instructions: opts.instructions,
      variables: opts.variables ?? null,
      project_id: opts.projectId ?? 'default',
      user_id: opts.userId ?? '',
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
  updated_at: string;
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

export async function parseFile(projectId: string, path: string): Promise<{ path: string; content: string; truncated: boolean }> {
  const url = new URL('/agent/files/parse', window.location.origin);
  url.searchParams.set('project_id', projectId);
  url.searchParams.set('path', path);
  const res = await apiFetch(url.toString(), {
    method: 'POST',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}
