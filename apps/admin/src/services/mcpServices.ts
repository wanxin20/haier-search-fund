import type { AxiosResponse } from "axios";
import api from "./api";
import type {
  McpServiceRecord,
  McpServiceDetailRecord,
  McpServiceCreateRequest,
  McpServiceUpdateRequest,
  McpServiceDiscoverResponse,
  McpServiceToolItem,
} from "../types/mcpService";

/** 列出 MCP 服务 */
export function listMcpServices(params?: {
  is_enabled?: boolean;
  keyword?: string;
}): Promise<AxiosResponse<{ items: McpServiceRecord[]; total: number }>> {
  return api.get("/mcp-services", { params });
}

/** 获取 MCP 服务详情 */
export function getMcpService(
  id: string,
): Promise<AxiosResponse<McpServiceDetailRecord>> {
  return api.get(`/mcp-services/${id}`);
}

/** 创建 MCP 服务 */
export function createMcpService(
  data: McpServiceCreateRequest,
): Promise<AxiosResponse<McpServiceDetailRecord>> {
  return api.post("/mcp-services", data);
}

/** 更新 MCP 服务 */
export function updateMcpService(
  id: string,
  data: McpServiceUpdateRequest,
): Promise<AxiosResponse<McpServiceDetailRecord>> {
  return api.patch(`/mcp-services/${id}`, data);
}

/** 删除 MCP 服务 */
export function deleteMcpService(id: string): Promise<AxiosResponse<void>> {
  return api.delete(`/mcp-services/${id}`);
}

/** 发现工具 */
export function discoverMcpTools(
  id: string,
): Promise<AxiosResponse<McpServiceDiscoverResponse>> {
  return api.post(`/mcp-services/${id}/discover`);
}

/** 查看已发现的工具列表 */
export function listMcpTools(
  id: string,
): Promise<AxiosResponse<McpServiceToolItem[]>> {
  return api.get(`/mcp-services/${id}/tools`);
}
