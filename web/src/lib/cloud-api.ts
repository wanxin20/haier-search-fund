// ── 云端直连基础设施 ──
// 登录成功后前端直接持有云端 JWT，所有云端 API 直连云端服务器，不走 haier_agent 反代

export const CLOUD_STORAGE_KEY = 'haier-cloud-token';
const CLOUD_REFRESH_KEY = 'haier-cloud-refresh';
export const CLOUD_URL_KEY = 'haier-cloud-url';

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

export function cloudToken(): string {
  return localStorage.getItem(CLOUD_STORAGE_KEY) ?? '';
}

// [云端已禁用] 原默认值 'http://139.217.226.70:5100'；留空以避免再硬编码云端地址
const DEFAULT_CLOUD_URL = '';

export function cloudBaseUrl(): string {
  return localStorage.getItem(CLOUD_URL_KEY) || DEFAULT_CLOUD_URL;
}

export function cloudHeaders(): Record<string, string> {
  const token = cloudToken();
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

// 并发 refresh 去重（防止多个 401 同时触发多次 refresh）
let _cloudRefreshing: Promise<string | null> | null = null;

async function _tryCloudRefresh(): Promise<string | null> {
  // [云端已禁用] 不再调用云端 /api/auth/refresh
  return null;

  // ── 以下为原实现，已整体注释（不可达） ────────────────────────
  // if (_cloudRefreshing) return _cloudRefreshing;
  // _cloudRefreshing = (async () => {
  //   const base = cloudBaseUrl();
  //   const refreshToken = localStorage.getItem(CLOUD_REFRESH_KEY);
  //   if (!refreshToken || !base) return null;
  //   try {
  //     const res = await fetch(`${base}/api/auth/refresh`, {
  //       method: 'POST',
  //       headers: { 'Content-Type': 'application/json' },
  //       body: JSON.stringify({ refresh_token: refreshToken }),
  //       signal: AbortSignal.timeout(10_000),
  //     });
  //     if (!res.ok) return null;
  //     const data = await res.json();
  //     if (data.access_token) {
  //       localStorage.setItem(CLOUD_STORAGE_KEY, data.access_token);
  //       if (data.refresh_token) localStorage.setItem(CLOUD_REFRESH_KEY, data.refresh_token);
  //       return data.access_token as string;
  //     }
  //     return null;
  //   } catch {
  //     return null;
  //   } finally {
  //     _cloudRefreshing = null;
  //   }
  // })();
  // return _cloudRefreshing;
}

export async function cloudFetch(_path: string, _init?: RequestInit): Promise<Response> {
  // [云端已禁用] 所有云端 HTTP 请求（jsonGet/Post/Put/Patch/Delete 全部走这里）统一短路
  throw new Error('云端服务已禁用');

  // ── 以下为原实现，已整体注释（不可达） ────────────────────────
  // const base = cloudBaseUrl();
  // if (!base) throw new Error('未连接到云端服务器，请重新登录');
  // const url = `${base}${path}`;
  //
  // // 组合超时信号和调用者信号
  // const timeout = AbortSignal.timeout(30_000);
  // const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
  //
  // const res = await fetch(url, { ...init, signal });
  //
  // // 401 时尝试刷新 token（去重）
  // if (res.status === 401) {
  //   const newToken = await _tryCloudRefresh();
  //   if (newToken) {
  //     const retryHeaders = new Headers(init?.headers);
  //     retryHeaders.set('Authorization', `Bearer ${newToken}`);
  //     const retryTimeout = AbortSignal.timeout(30_000);
  //     const retrySignal = init?.signal ? AbortSignal.any([init.signal, retryTimeout]) : retryTimeout;
  //     return fetch(url, { ...init, headers: retryHeaders, signal: retrySignal });
  //   }
  // }
  //
  // return res;
}

/** 云端 API 错误 —— 携带后端返回的 code/message/detail，调用方可用 e.message 显示原文 */
export class CloudApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, detail?: Record<string, unknown>) {
    super(message);
    this.name = 'CloudApiError';
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

/** 统一从失败响应中解析后端标准错误体：{code, message, detail}。
 *  供 cloudFetch 的非 jsonXxx 使用者（如 Blob 下载、FormData 上传）复用。 */
export async function throwFromResponse(res: Response): Promise<never> {
  let code = `HTTP_${res.status}`;
  let message = `${res.status} ${res.statusText}`;
  let detail: Record<string, unknown> | undefined;
  try {
    const body = await res.json();
    if (body && typeof body === 'object') {
      if (typeof body.message === 'string' && body.message) message = body.message;
      if (typeof body.code === 'string' && body.code) code = body.code;
      if (body.detail && typeof body.detail === 'object') detail = body.detail;
    }
  } catch {
    // body 不是 JSON 或为空 — 沿用 statusText
  }
  throw new CloudApiError(res.status, code, message, detail);
}

export async function jsonPost<T>(path: string, body: unknown): Promise<T> {
  const res = await cloudFetch(path, { method: 'POST', headers: cloudHeaders(), body: JSON.stringify(body) });
  if (!res.ok) await throwFromResponse(res);
  return res.json();
}

export async function jsonGet<T>(path: string): Promise<T> {
  const res = await cloudFetch(path, { headers: cloudHeaders() });
  if (!res.ok) await throwFromResponse(res);
  return res.json();
}

export async function jsonGetList<T>(path: string): Promise<T[]> {
  const data = await jsonGet<{ items: T[]; total: number } | T[]>(path);
  if (Array.isArray(data)) return data;
  return data.items ?? [];
}

export async function jsonPut<T>(path: string, body: unknown): Promise<T> {
  const res = await cloudFetch(path, { method: 'PUT', headers: cloudHeaders(), body: JSON.stringify(body) });
  if (!res.ok) await throwFromResponse(res);
  return res.json();
}

export async function jsonPatch<T>(path: string, body: unknown): Promise<T> {
  const res = await cloudFetch(path, { method: 'PATCH', headers: cloudHeaders(), body: JSON.stringify(body) });
  if (!res.ok) await throwFromResponse(res);
  return res.json();
}

export async function jsonDelete<T>(path: string): Promise<T> {
  const res = await cloudFetch(path, { method: 'DELETE', headers: cloudHeaders() });
  if (!res.ok) await throwFromResponse(res);
  return res.json();
}

/** 把云端 token 同步给 haier_agent（存入 keyring，供 memory sync 等后台任务使用）。
 *
 * [云端已禁用] 云端登录不再发生，token 同步也无意义；直接 no-op。
 */
export async function syncTokenToAgent(_cloudToken: string, _refreshToken: string | null) {
  return;

  // ── 以下为原实现，已整体注释（不可达） ────────────────────────
  // try {
  //   const { authHeaders } = await import('./api');
  //   await fetch('/agent/auth/sync-token', {
  //     method: 'POST',
  //     headers: { ...authHeaders(), 'Content-Type': 'application/json' },
  //     body: JSON.stringify({
  //       cloud_token: cloudToken,
  //       cloud_refresh_token: refreshToken,
  //     }),
  //   });
  // } catch {
  //   // haier_agent 不可达时静默失败，不影响前端登录
  // }
}

// ── Re-export all service modules so existing imports don't break ──

export * from './services/cloud-auth';
export * from './services/cloud-projects';
export * from './services/cloud-users';
export * from './services/cloud-skills';
export * from './services/cloud-vfs';
export * from './services/cloud-memory';
export * from './services/cloud-mcp';
export * from './services/cloud-workflows';
