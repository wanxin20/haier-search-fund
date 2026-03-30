export interface WsRecord {
  id: string;
  name: string;
  description: string | null;
  owner_id: string;
  member_count: number | null;
  created_at: string | null;
  updated_at?: string | null;
}

export interface WorkspaceMember {
  user_id: string;
  username: string;
  display_name: string | null;
  role: "owner" | "member";
  joined_at: string | null;
}

export interface WorkspaceMemberListResponse {
  items: WorkspaceMember[];
  total: number;
}

export interface CreateWorkspaceRequest {
  name: string;
  description?: string;
}

export interface UpdateWorkspaceRequest {
  name?: string;
  description?: string;
}
