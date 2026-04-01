// ── 云端直连基础设施 ──
// 登录成功后前端直接持有云端 JWT，所有云端 API 直连云端服务器，不走 haier_agent 反代

const CLOUD_STORAGE_KEY = 'haier-cloud-token';
const CLOUD_REFRESH_KEY = 'haier-cloud-refresh';
const CLOUD_URL_KEY = 'haier-cloud-url';

/** 登录成功后保存云端凭据（localStorage 支持多标签页共享） */
export function storeCloudCredentials(token: string, refreshToken: string | null, serverUrl: string) {
  localStorage.setItem(CLOUD_STORAGE_KEY, token);
  if (refreshToken) localStorage.setItem(CLOUD_REFRESH_KEY, refreshToken);
  localStorage.setItem(CLOUD_URL_KEY, serverUrl);
}

/** 登出时清除 token（保留 server_url，下次登录仍需要） */
export function clearCloudCredentials() {
  localStorage.removeItem(CLOUD_STORAGE_KEY);
  localStorage.removeItem(CLOUD_REFRESH_KEY);
}

function cloudToken(): string {
  return localStorage.getItem(CLOUD_STORAGE_KEY) ?? '';
}

function cloudBaseUrl(): string {
  return localStorage.getItem(CLOUD_URL_KEY) ?? '';
}

function cloudHeaders(): Record<string, string> {
  const token = cloudToken();
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

// 并发 refresh 去重（防止多个 401 同时触发多次 refresh）
let _cloudRefreshing: Promise<string | null> | null = null;

async function _tryCloudRefresh(): Promise<string | null> {
  if (_cloudRefreshing) return _cloudRefreshing;
  _cloudRefreshing = (async () => {
    const base = cloudBaseUrl();
    const refreshToken = localStorage.getItem(CLOUD_REFRESH_KEY);
    if (!refreshToken || !base) return null;
    try {
      const res = await fetch(`${base}/api/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
        signal: AbortSignal.timeout(10_000),
      });
      if (!res.ok) return null;
      const data = await res.json();
      if (data.access_token) {
        localStorage.setItem(CLOUD_STORAGE_KEY, data.access_token);
        if (data.refresh_token) localStorage.setItem(CLOUD_REFRESH_KEY, data.refresh_token);
        return data.access_token as string;
      }
      return null;
    } catch {
      return null;
    } finally {
      _cloudRefreshing = null;
    }
  })();
  return _cloudRefreshing;
}

async function cloudFetch(path: string, init?: RequestInit): Promise<Response> {
  const base = cloudBaseUrl();
  if (!base) throw new Error('未连接到云端服务器，请重新登录');
  const url = `${base}${path}`;

  // 组合超时信号和调用者信号
  const timeout = AbortSignal.timeout(30_000);
  const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout;

  const res = await fetch(url, { ...init, signal });

  // 401 时尝试刷新 token（去重）
  if (res.status === 401) {
    const newToken = await _tryCloudRefresh();
    if (newToken) {
      const retryHeaders = new Headers(init?.headers);
      retryHeaders.set('Authorization', `Bearer ${newToken}`);
      const retryTimeout = AbortSignal.timeout(30_000);
      const retrySignal = init?.signal ? AbortSignal.any([init.signal, retryTimeout]) : retryTimeout;
      return fetch(url, { ...init, headers: retryHeaders, signal: retrySignal });
    }
  }

  return res;
}

async function jsonPost<T>(path: string, body: unknown): Promise<T> {
  const res = await cloudFetch(path, { method: 'POST', headers: cloudHeaders(), body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonGet<T>(path: string): Promise<T> {
  const res = await cloudFetch(path, { headers: cloudHeaders() });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonGetList<T>(path: string): Promise<T[]> {
  const data = await jsonGet<{ items: T[]; total: number } | T[]>(path);
  if (Array.isArray(data)) return data;
  return data.items ?? [];
}

async function jsonPut<T>(path: string, body: unknown): Promise<T> {
  const res = await cloudFetch(path, { method: 'PUT', headers: cloudHeaders(), body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonPatch<T>(path: string, body: unknown): Promise<T> {
  const res = await cloudFetch(path, { method: 'PATCH', headers: cloudHeaders(), body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonDelete<T>(path: string): Promise<T> {
  const res = await cloudFetch(path, { method: 'DELETE', headers: cloudHeaders() });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/** 把云端 token 同步给 haier_agent（存入 keyring，供 memory sync 等后台任务使用） */
async function syncTokenToAgent(cloudToken: string, refreshToken: string | null) {
  try {
    const { authHeaders } = await import('./api');
    await fetch('/agent/auth/sync-token', {
      method: 'POST',
      headers: { ...authHeaders(), 'Content-Type': 'application/json' },
      body: JSON.stringify({
        cloud_token: cloudToken,
        cloud_refresh_token: refreshToken,
      }),
    });
  } catch {
    // haier_agent 不可达时静默失败，不影响前端登录
  }
}

// ── Auth（直连云端）──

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
  try {
    const data = await jsonPost<{
      access_token: string;
      refresh_token: string;
      user: CloudUser;
    }>('/api/auth/login', { username, password });

    if (data.access_token) {
      // 保存云端凭据到 localStorage，后续所有请求直连
      storeCloudCredentials(
        data.access_token,
        data.refresh_token ?? null,
        cloudBaseUrl(),
      );
      // 同步 token 给 haier_agent（供 memory sync 等后台任务使用，不阻塞登录）
      syncTokenToAgent(data.access_token, data.refresh_token ?? null)
        .catch(() => console.warn('无法同步 token 到本地 Agent，记忆同步可能不可用'));
      return { ok: true, user: data.user };
    }
    return { ok: false, error: '登录响应缺少 token' };
  } catch (e) {
    return { ok: false, error: e instanceof Error ? e.message : String(e) };
  }
}

export async function cloudLogout(): Promise<void> {
  clearCloudCredentials();
}

export async function cloudMe(): Promise<{ ok: boolean; user: CloudUser }> {
  const user = await jsonGet<CloudUser>('/api/auth/me');
  return { ok: true, user };
}

export async function cloudAuthStatus(): Promise<{ authenticated: boolean; user?: CloudUser }> {
  const token = cloudToken();
  if (!token) return { authenticated: false };
  try {
    const { user } = await cloudMe();
    return { authenticated: true, user };
  } catch {
    return { authenticated: false };
  }
}

/**
 * 初始化云端服务器地址。在 App 启动时调用一次。
 * 从 haier_agent 的 /health 或配置获取，或使用默认值。
 */
export function initCloudUrl(serverUrl: string) {
  if (!localStorage.getItem(CLOUD_URL_KEY)) {
    localStorage.setItem(CLOUD_URL_KEY, serverUrl);
  }
}

// ── Projects ──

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
  return jsonGetList('/api/projects');
}

export async function getProject(id: string): Promise<Project> {
  return jsonGet(`/api/projects/${id}`);
}

export async function createProject(data: {
  workspace_id: string;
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

export interface ProjectTimelineEvent {
  action: string;
  detail: { current: string | null; target: string | null; allowed: string[] | null };
  created_at: string | null;
  user_id: string | null;
}

export async function getProjectTimeline(id: string): Promise<{ project_id: string; events: ProjectTimelineEvent[] }> {
  return jsonGet(`/api/projects/${id}/timeline`);
}

// ── Workspaces ──

export interface Workspace {
  id: string;
  name: string;
  description: string | null;
  owner_id: string;
  created_at: string;
}

export async function getWorkspaces(): Promise<Workspace[]> {
  return jsonGetList('/api/workspaces');
}

export async function createWorkspace(data: {
  name: string;
  description?: string;
}): Promise<Workspace> {
  return jsonPost('/api/workspaces', data);
}

export async function updateWorkspace(id: string, data: {
  name?: string;
  description?: string;
}): Promise<Workspace> {
  return jsonPatch(`/api/workspaces/${id}`, data);
}

export async function deleteWorkspace(id: string): Promise<{ detail: string }> {
  return jsonDelete(`/api/workspaces/${id}`);
}

// ── Workspace Members ──

export interface WorkspaceMember {
  user_id: string;
  username: string;
  display_name: string | null;
  role: 'owner' | 'member';
}

export async function getWorkspaceMembers(workspaceId: string): Promise<WorkspaceMember[]> {
  return jsonGetList(`/api/workspaces/${workspaceId}/members`);
}

export async function addWorkspaceMember(workspaceId: string, userId: string, role: 'member' | 'owner' = 'member'): Promise<WorkspaceMember> {
  return jsonPost(`/api/workspaces/${workspaceId}/members`, { user_id: userId, role });
}

export async function removeWorkspaceMember(workspaceId: string, userId: string): Promise<{ detail: string }> {
  return jsonDelete(`/api/workspaces/${workspaceId}/members/${userId}`);
}

// ── Users（用于成员搜索）──

// 用户列表缓存（用户变化不频繁，缓存 60s 避免每次搜索都请求）
let _usersCache: { data: CloudUser[]; ts: number } | null = null;
const USERS_CACHE_TTL = 60_000;

export async function searchUsers(query: string): Promise<CloudUser[]> {
  // 服务端 GET /api/users 暂不支持 search 参数，拉取全量后前端过滤
  // 仅 admin/group_leader 可调用此接口
  const now = Date.now();
  if (!_usersCache || now - _usersCache.ts > USERS_CACHE_TTL) {
    const data = await jsonGetList<CloudUser>('/api/users');
    _usersCache = { data, ts: now };
  }
  const q = query.toLowerCase();
  return _usersCache.data.filter(u =>
    u.username.toLowerCase().includes(q) ||
    (u.display_name ?? '').toLowerCase().includes(q)
  );
}

// ── Roles ──

export async function getMyPermissions(): Promise<{ role: string; permissions: string[] }> {
  return jsonGet('/api/roles/me');
}

// ── Cloud Skills ──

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
  return jsonGetList('/api/skills');
}

export async function getSkillDetail(id: string): Promise<CloudSkill> {
  return jsonGet(`/api/skills/${id}`);
}

export async function installSkill(skillId: string, projectId: string): Promise<unknown> {
  return jsonPost(`/api/skills/${skillId}/install`, { project_id: projectId });
}

export async function downloadSkillZip(skillId: string): Promise<Blob> {
  const res = await cloudFetch(`/api/skills/${skillId}/download`, { headers: cloudHeaders() });
  if (!res.ok) throw new Error(`下载失败: ${res.status} ${res.statusText}`);
  return res.blob();
}

// ── Client Config ──

export interface ClientConfig {
  announcements: Array<{ id: string; title: string; content: string }>;
  force_logout: boolean;
  skill_updates: Record<string, string>;
}

export async function getClientConfig(): Promise<ClientConfig> {
  return jsonGet('/api/config');
}

// ── VFS (Virtual File System) ──

export interface VFSNode {
  type: 'directory' | 'file';
  id: string;
  name: string;
  path: string;
  parent_id: string | null;
  size: number | null;
  mime_type: string | null;
}

/** 获取项目的完整文件目录树 */
export async function getFileTree(projectId: string): Promise<VFSNode[]> {
  return jsonGet(`/api/files/tree/${projectId}`);
}

/** 创建虚拟文件夹 */
export async function createDirectory(projectId: string, name: string, parentId?: string): Promise<VFSNode> {
  return jsonPost('/api/files/directory', {
    project_id: projectId,
    name,
    ...(parentId && { parent_id: parentId }),
  });
}

/** 上传文件到云端 VFS */
export async function uploadFileVFS(
  projectId: string,
  file: File,
  directoryId?: string,
  onProgress?: (pct: number) => void,
): Promise<VFSNode> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const base = cloudBaseUrl();
    if (!base) { reject(new Error('未连接到云端服务器')); return; }

    const url = new URL(`${base}/api/files/upload`);
    url.searchParams.set('project_id', projectId);
    if (directoryId) url.searchParams.set('directory_id', directoryId);

    xhr.open('POST', url.toString());

    const token = cloudToken();
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);

    if (onProgress) {
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
      };
    }

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        reject(new Error(`上传失败: ${xhr.status}`));
      }
    };
    xhr.onerror = () => reject(new Error('上传网络错误'));

    const form = new FormData();
    form.append('file', file);
    xhr.send(form);
  });
}

/** 获取文件下载地址（供 agent 系统提示引用） */
export function getFileDownloadUrl(fileId: string): string {
  return `${cloudBaseUrl()}/api/files/${fileId}/download`;
}

/** 下载文件 */
export async function downloadFileVFS(fileId: string): Promise<Blob> {
  const res = await cloudFetch(`/api/files/${fileId}/download`, { headers: cloudHeaders() });
  if (!res.ok) throw new Error(`下载失败: ${res.status}`);
  return res.blob();
}

/** 删除文件 */
export async function deleteFileVFS(fileId: string): Promise<{ detail: string }> {
  return jsonDelete(`/api/files/${fileId}`);
}

/** 手动索引文件到知识库 */
export async function indexFileVFS(fileId: string, projectId: string): Promise<{ detail: string }> {
  const res = await cloudFetch(`/api/knowledge/index/${fileId}?project_id=${projectId}`, {
    method: 'POST',
    headers: cloudHeaders(),
  });
  if (!res.ok) throw new Error(`索引失败: ${res.status}`);
  return res.json();
}

// ── Memory Sync ──

export interface CloudMemory {
  id: string;
  project_id: string;
  category: string;
  key: string;
  content: string;
  version: number;
}

// TODO: Phase 2 — add cloud memory sync (getCloudMemories) here
