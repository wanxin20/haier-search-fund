export interface UserInfo {
  id: string;
  username: string;
  email: string;
  display_name: string | null;
  role: string;
  status?: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user?: UserInfo;
}
