import api from "./api";
import type { AxiosResponse } from "axios";
import type { UserInfo, TokenResponse, LoginRequest } from "../types";

export function login(data: LoginRequest): Promise<AxiosResponse<TokenResponse>> {
  return api.post("/auth/login", data);
}

export function getMe(): Promise<AxiosResponse<UserInfo>> {
  return api.get("/auth/me");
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
