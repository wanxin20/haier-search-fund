import api from "./api";
import type { AxiosResponse } from "axios";
import type {
  DashboardData,
  ConfigRecord,
  ConfigUpdateRequest,
  PaginatedResponse,
  AuditRecord,
} from "../types";

export function getDashboard(): Promise<AxiosResponse<DashboardData>> {
  return api.get("/admin/dashboard");
}

export function listConfig(): Promise<AxiosResponse<ConfigRecord[]>> {
  return api.get("/admin/config");
}

export function updateConfig(
  configId: string,
  data: ConfigUpdateRequest
): Promise<AxiosResponse<{ id: string; key: string; detail: string }>> {
  return api.put(`/admin/config/${configId}`, data);
}

export function listAuditLogs(params: {
  offset: number;
  limit: number;
  action?: string;
  resource_type?: string;
}): Promise<AxiosResponse<PaginatedResponse<AuditRecord>>> {
  return api.get("/admin/audit-logs", { params });
}
