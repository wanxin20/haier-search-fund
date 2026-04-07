import api from "./api";
import type { AxiosResponse } from "axios";
import type { UserInfo, TokenResponse, LoginRequest, MyPermissionsResponse } from "../types";

export function login(data: LoginRequest): Promise<AxiosResponse<TokenResponse>> {
  return api.post("/auth/login", data);
}

export function getMe(): Promise<AxiosResponse<UserInfo>> {
  return api.get("/auth/me");
}

export function getMyPermissions(): Promise<AxiosResponse<MyPermissionsResponse>> {
  return api.get("/roles/me");
}

export function logout(data: {
  access_token: string;
  refresh_token?: string;
}): Promise<AxiosResponse<{ detail: string }>> {
  return api.post("/auth/logout", data);
}

export function register(data: {
  username: string;
  email: string;
  password: string;
  display_name?: string;
  role?: string;
}): Promise<AxiosResponse<UserInfo>> {
  return api.post("/auth/register", data);
}
