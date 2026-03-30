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

export function authHeaders(): Record<string, string> {
  return {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${getToken()}`,
  };
}

async function jsonGet<T>(path: string, params?: Record<string, string>): Promise<T> {
  const url = new URL(path, window.location.origin);
  if (params) Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
  const res = await apiFetch(url.toString(), { headers: authHeaders() });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

// ── Chat ──

export async function postChat(
  message: string,
  opts: { projectId?: string; sessionId?: string; model?: string; context?: Record<string, unknown> } = {},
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

export type HealthData = {
  status: string;
  version: string;
  uptime_seconds: number;
  memory_mb: number;
  cpu_percent: number;
};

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

export async function uploadFile(file: File, dest: string = ''): Promise<{ ok: boolean; path: string; size: number }> {
  const form = new FormData();
  form.append('file', file);
  const url = new URL('/agent/files/upload', window.location.origin);
  if (dest) url.searchParams.set('dest', dest);
  const token = getToken();
  const res = await apiFetch(url.toString(), {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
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

// ── Memory ──

export interface MemoryItem {
  key: string;
  value: string;
  category: string;
}

export async function getMemory(category?: string): Promise<MemoryItem[]> {
  return jsonGet('/agent/memory', category ? { category } : undefined);
}

// ── Memory mutations ──

export async function putMemory(key: string, value: string, category: string = 'general'): Promise<void> {
  const res = await apiFetch(`${baseUrl()}/agent/memory`, {
    method: 'PUT',
    headers: authHeaders(),
    body: JSON.stringify({ key, value, category }),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
}

export async function deleteMemory(key: string): Promise<void> {
  const url = new URL('/agent/memory', window.location.origin);
  url.searchParams.set('key', key);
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

export async function installSkillLocal(skillId: string): Promise<{ ok: boolean; name: string; message: string }> {
  // 1. 从云端下载技能 zip 包（经 haier_agent 反代）
  const dlRes = await apiFetch(`/api/proxy/api/skills/${skillId}/download`, {
    headers: authHeaders(),
  });
  if (!dlRes.ok) throw new Error(`下载失败: ${dlRes.status} ${dlRes.statusText}`);
  const blob = await dlRes.blob();

  // 2. 把 zip 发给本地 haier_agent 解压到 ~/.claude/skills/
  const form = new FormData();
  form.append('file', blob, `${skillId}.zip`);
  const token = getToken();
  const extractRes = await apiFetch('/agent/skills/install', {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: form,
  });
  if (!extractRes.ok) throw new Error(`${extractRes.status} ${extractRes.statusText}`);
  return extractRes.json();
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

export interface SessionInfo {
  session_id: string;
  project_id: string;
  title: string;
  created_at: string;
}

export async function getSessions(projectId: string = 'default'): Promise<SessionInfo[]> {
  return jsonGet('/agent/sessions', { project_id: projectId });
}

export async function deleteSession(sessionId: string): Promise<void> {
  const url = new URL('/agent/sessions', window.location.origin);
  url.searchParams.set('session_id', sessionId);
  const res = await apiFetch(url.toString(), {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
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
