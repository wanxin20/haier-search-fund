import api from "./api";
import type { AxiosResponse } from "axios";
import type { PaginatedResponse, WsRecord } from "../types";

export function listWorkspaces(params: {
  offset: number;
  limit: number;
}): Promise<AxiosResponse<PaginatedResponse<WsRecord>>> {
  return api.get("/workspaces", { params });
}
