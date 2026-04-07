/** MCP 服务工具项 */
export interface McpServiceToolItem {
  id: string;
  tool_name: string;
  description: string | null;
  input_schema: Record<string, unknown> | null;
}

/** MCP 服务列表项 */
export interface McpServiceRecord {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  type: string;
  url: string | null;
  command: string | null;
  args: string[] | null;
  headers: Record<string, string> | null;
  env: Record<string, string> | null;
  is_enabled: boolean;
  sort_order: number;
  tool_count: number;
  created_at: string | null;
  updated_at: string | null;
}

/** MCP 服务详情（含工具列表） */
export interface McpServiceDetailRecord extends McpServiceRecord {
  tools: McpServiceToolItem[];
}

/** 创建 MCP 服务请求 */
export interface McpServiceCreateRequest {
  name: string;
  slug: string;
  description?: string;
  type: string;
  url?: string;
  command?: string;
  args?: string[];
  headers?: Record<string, string>;
  env?: Record<string, string>;
  is_enabled?: boolean;
  sort_order?: number;
}

/** 更新 MCP 服务请求 */
export interface McpServiceUpdateRequest {
  name?: string;
  description?: string;
  type?: string;
  url?: string;
  command?: string;
  args?: string[];
  headers?: Record<string, string>;
  env?: Record<string, string>;
  is_enabled?: boolean;
  sort_order?: number;
}

/** 工具发现响应 */
export interface McpServiceDiscoverResponse {
  discovered: number;
  tools: McpServiceToolItem[];
}
