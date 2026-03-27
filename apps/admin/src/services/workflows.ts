import api from "./api";
import type { AxiosResponse } from "axios";
import type { PaginatedResponse, WfRecord } from "../types";

export function listWorkflows(params: {
  limit: number;
  project_id?: string;
}): Promise<AxiosResponse<PaginatedResponse<WfRecord>>> {
  return api.get("/workflows", { params });
}
