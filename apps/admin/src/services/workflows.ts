import api from "./api";
import type { AxiosResponse } from "axios";
import type { PaginatedResponse, WfRecord, WfDetail } from "../types";

export function listWorkflows(params: {
  limit: number;
  offset?: number;
  keyword?: string;
}): Promise<AxiosResponse<PaginatedResponse<WfRecord>>> {
  return api.get("/workflows", { params });
}

export function getWorkflow(id: string): Promise<AxiosResponse<WfDetail>> {
  return api.get(`/workflows/${id}`);
}
