// ── Users（用于成员搜索）──

import { jsonGetList, jsonGet } from '../cloud-api';
import type { CloudUser } from './cloud-auth';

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
