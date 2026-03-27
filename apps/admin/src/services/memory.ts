import api from "./api";
import type { AxiosResponse } from "axios";
import type { PaginatedResponse, MemoryRecord } from "../types";

export function listMemories(
  projectId: string,
  params?: { category?: string; offset?: number; limit?: number }
): Promise<AxiosResponse<PaginatedResponse<MemoryRecord>>> {
  return api.get(`/memory/${projectId}`, { params });
}
