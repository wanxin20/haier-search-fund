export interface UserRecord {
  id: string;
  username: string;
  email: string;
  display_name: string | null;
  role: string;
  status: string;
  created_at: string | null;
}

export interface CreateUserRequest {
  username: string;
  email: string;
  password: string;
  display_name?: string;
  role?: string;
}

export interface UpdateUserRequest {
  display_name?: string;
  email?: string;
  role?: string;
}

export interface ResetPasswordRequest {
  new_password: string;
}

export interface UserStatusRequest {
  status: string;
}

export interface UserRoleRequest {
  role: string;
}
