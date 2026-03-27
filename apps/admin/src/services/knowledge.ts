import api from "./api";
import type { AxiosResponse } from "axios";
import type { IndexStatusItem } from "../types";

export function getIndexStatus(
  projectId: string
): Promise<AxiosResponse<IndexStatusItem[]>> {
  return api.get(`/knowledge/index/status/${projectId}`);
}
