// ── Auth（直连云端）──

import {
  storeCloudCredentials,
  clearCloudCredentials,
  cloudToken,
  cloudBaseUrl,
  syncTokenToAgent,
  jsonPost,
  jsonGet,
  CLOUD_URL_KEY,
} from '../cloud-api';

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
      storeCloudCredentials(
        data.access_token,
        data.refresh_token ?? null,
        cloudBaseUrl(),
      );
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
