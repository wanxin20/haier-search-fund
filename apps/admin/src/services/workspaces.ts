import api from "./api";
import type { AxiosResponse } from "axios";
import type {
  PaginatedResponse,
  WsRecord,
  WorkspaceMember,
  WorkspaceMemberListResponse,
  CreateWorkspaceRequest,
  UpdateWorkspaceRequest,
  MessageResponse,
} from "../types";

export function listWorkspaces(params: {
  offset: number;
  limit: number;
}): Promise<AxiosResponse<PaginatedResponse<WsRecord>>> {
  return api.get("/workspaces", { params });
}

export function createWorkspace(
  data: CreateWorkspaceRequest
): Promise<AxiosResponse<WsRecord>> {
  return api.post("/workspaces", data);
}

export function updateWorkspace(
  workspaceId: string,
  data: UpdateWorkspaceRequest
): Promise<AxiosResponse<WsRecord>> {
  return api.patch(`/workspaces/${workspaceId}`, data);
}

export function deleteWorkspace(
  workspaceId: string
): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/workspaces/${workspaceId}`);
}

export function listMembers(
  workspaceId: string
): Promise<AxiosResponse<WorkspaceMemberListResponse>> {
  return api.get(`/workspaces/${workspaceId}/members`);
}

export function addMember(
  workspaceId: string,
  userId: string
): Promise<AxiosResponse<WorkspaceMember>> {
  return api.post(`/workspaces/${workspaceId}/members`, { user_id: userId });
}

export function removeMember(
  workspaceId: string,
  userId: string
): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/workspaces/${workspaceId}/members/${userId}`);
}
