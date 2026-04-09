import api from "./api";
import type { AxiosResponse } from "axios";
import type { TokenResponse } from "../types";

export interface SSOAuthorizeResponse {
  authorize_url: string;
  state: string;
}

/** 获取 IAMA SSO 授权跳转 URL */
export function getSSOAuthorizeUrl(
  redirectUri: string,
): Promise<AxiosResponse<SSOAuthorizeResponse>> {
  return api.get("/sso/authorize", { params: { redirect_uri: redirectUri } });
}

/** 用 IAMA 授权码换取本地 JWT */
export function ssoCallback(
  code: string,
  state: string,
): Promise<AxiosResponse<TokenResponse>> {
  return api.post("/sso/callback", { code, state });
}
