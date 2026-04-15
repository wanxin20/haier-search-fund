import api from "./api";
import type { AxiosResponse } from "axios";
import type {
  PaginatedResponse, ProjectRecord, CreateProjectRequest, UpdateProjectRequest,
  ProjectMemberListResponse, ProjectMember,
  TimelineResponse,
} from "../types";

export function listProjects(params: {
  offset: number;
  limit: number;
  keyword?: string;
}): Promise<AxiosResponse<PaginatedResponse<ProjectRecord>>> {
  return api.get("/projects", { params });
}

export function createProject(
  body: CreateProjectRequest
): Promise<AxiosResponse<ProjectRecord>> {
  return api.post("/projects", body);
}

export function updateProject(
  projectId: string,
  body: UpdateProjectRequest
): Promise<AxiosResponse<ProjectRecord>> {
  return api.patch(`/projects/${projectId}`, body);
}

export function deleteProject(
  projectId: string
): Promise<AxiosResponse<{ detail: string }>> {
  return api.delete(`/projects/${projectId}`);
}

export function getProject(
  projectId: string
): Promise<AxiosResponse<ProjectRecord>> {
  return api.get(`/projects/${projectId}`);
}

export function getProjectTimeline(
  projectId: string
): Promise<AxiosResponse<TimelineResponse>> {
  return api.get(`/projects/${projectId}/timeline`);
}

export function updateProjectStage(
  projectId: string,
  stage: string
): Promise<AxiosResponse<ProjectRecord>> {
  return api.put(`/projects/${projectId}/stage`, { stage });
}

// ── 项目成员管理 ─────────────────────────────────────────────

export function listProjectMembers(
  projectId: string
): Promise<AxiosResponse<ProjectMemberListResponse>> {
  return api.get(`/projects/${projectId}/members`);
}

export function addProjectMember(
  projectId: string,
  userId: string
): Promise<AxiosResponse<ProjectMember>> {
  return api.post(`/projects/${projectId}/members`, { user_id: userId });
}

export function removeProjectMember(
  projectId: string,
  userId: string
): Promise<AxiosResponse<{ detail: string }>> {
  return api.delete(`/projects/${projectId}/members/${userId}`);
}
