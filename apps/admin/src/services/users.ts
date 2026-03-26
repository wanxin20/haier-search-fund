import api from "./api";
import type { AxiosResponse } from "axios";
import type { PaginatedResponse, UserRecord, MessageResponse } from "../types";

export function listUsers(params: {
  offset: number;
  limit: number;
}): Promise<AxiosResponse<PaginatedResponse<UserRecord>>> {
  return api.get("/users", { params });
}

export function updateUserStatus(
  userId: string,
  status: string
): Promise<AxiosResponse<{ id: string; status: string }>> {
  return api.put(`/users/${userId}/status`, { status });
}

export function deleteUser(userId: string): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/users/${userId}`);
}
