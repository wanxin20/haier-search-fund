import api from "./api";
import type { AxiosResponse } from "axios";
import type {
  PaginatedResponse, UserRecord, MessageResponse, UpdateUserRequest, ResetPasswordRequest,
} from "../types";

export function listUsers(params: {
  offset: number;
  limit: number;
  keyword?: string;
}): Promise<AxiosResponse<PaginatedResponse<UserRecord>>> {
  return api.get("/users", { params });
}

export function updateUserStatus(
  userId: string,
  status: string
): Promise<AxiosResponse<{ id: string; status: string }>> {
  return api.put(`/users/${userId}/status`, { status });
}

export function updateUser(
  userId: string,
  body: UpdateUserRequest
): Promise<AxiosResponse<{ id: string; detail: string }>> {
  return api.patch(`/users/${userId}`, body);
}

export function resetPassword(
  userId: string,
  body: ResetPasswordRequest
): Promise<AxiosResponse<MessageResponse>> {
  return api.put(`/users/${userId}/reset-password`, body);
}

export function deleteUser(userId: string): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/users/${userId}`);
}
