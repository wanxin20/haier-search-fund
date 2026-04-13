import api from "./api";
import type { AxiosResponse } from "axios";
import type { PaginatedResponse, WfRecord } from "../types";

export function listWorkflows(params: {
  limit: number;
  offset?: number;
}): Promise<AxiosResponse<PaginatedResponse<WfRecord>>> {
  return api.get("/workflows", { params });
}
