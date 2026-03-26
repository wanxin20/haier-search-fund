import api from "./api";
import type { AxiosResponse } from "axios";
import type { PaginatedResponse, ProjectRecord } from "../types";

export function listProjects(params: {
  offset: number;
  limit: number;
}): Promise<AxiosResponse<PaginatedResponse<ProjectRecord>>> {
  return api.get("/projects", { params });
}

export function updateProjectStage(
  projectId: string,
  stage: string
): Promise<AxiosResponse<ProjectRecord>> {
  return api.put(`/projects/${projectId}/stage`, { stage });
}
