// ── Cloud MCP 服务 + Agent 本地安装 ──

import { jsonGet } from '../cloud-api';
import { authHeaders } from '../api';
import { apiFetch } from '../fetch-client';

// ── 类型定义 ──

/** /api/mcp-services/enabled 返回的 Claude Code settings.json 格式 */
export interface McpEnabledConfig {
  mcpServers: Record<string, McpServerConfig>;
}

/** 单个 MCP 服务器配置（SSE 或 Stdio） */
export interface McpServerConfig {
  type?: 'sse' | 'stdio';
  url?: string;
  command?: string;
  args?: string[];
  headers?: Record<string, string>;
  env?: Record<string, string>;
}

/** 前端展示用的扁平结构 */
export interface McpServiceItem {
  slug: string;
  type: 'sse' | 'stdio';
  url: string | null;
  command: string | null;
  args: string[];
  headers: Record<string, string> | null;
  env: Record<string, string> | null;
}

// ── API 函数 ──

/** 获取所有已启用 MCP 服务配置（任何登录用户可调用） */
export async function getEnabledMcpServices(): Promise<McpEnabledConfig> {
  return jsonGet('/api/mcp-services/enabled');
}

/** 获取已启用服务列表（转为前端展示格式） */
export async function getEnabledMcpServiceList(): Promise<McpServiceItem[]> {
  const data = await getEnabledMcpServices();
  const servers = data.mcpServers ?? {};
  return Object.entries(servers).map(([slug, cfg]) => ({
    slug,
    type: cfg.type ?? (cfg.url ? 'sse' : 'stdio'),
    url: cfg.url ?? null,
    command: cfg.command ?? null,
    args: cfg.args ?? [],
    headers: cfg.headers ?? null,
    env: cfg.env ?? null,
  }));
}

// ── Agent 本地安装 ──

/** Agent 本地 MCP 配置状态 */
export interface McpLocalStatus {
  installed: boolean;
  path: string;
  server_count: number;
  servers: Record<string, McpServerConfig>;
}

/** 查询 Agent 本地 MCP 配置状态 */
export async function getLocalMcpConfig(): Promise<McpLocalStatus> {
  const res = await apiFetch('/agent/mcp/config', { headers: authHeaders() });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/** 将云端 MCP 配置安装到 Agent 本地 */
export async function installMcpConfig(config: McpEnabledConfig): Promise<McpLocalStatus> {
  const res = await apiFetch('/agent/mcp/install', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify(config),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/** 删除 Agent 本地 MCP 配置 */
export async function removeLocalMcpConfig(): Promise<void> {
  const res = await apiFetch('/agent/mcp/config', {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
}
