export interface ProjectRecord {
  id: string;
  name: string;
  description: string | null;
  owner_id: string | null;
  stage: string;
  priority: string;
  member_count: number | null;
  created_at: string | null;
  updated_at?: string | null;
}

export interface CreateProjectRequest {
  name: string;
  description?: string;
}

export interface UpdateProjectRequest {
  name?: string;
  description?: string;
  priority?: string;
}

export interface StageUpdateRequest {
  stage: string;
}

// ── 项目成员 ─────────────────────────────────────────────────

export interface ProjectMember {
  user_id: string;
  username: string;
  display_name: string | null;
  role: "owner" | "member";
  joined_at: string | null;
}

export interface ProjectMemberListResponse {
  items: ProjectMember[];
  total: number;
}

// ── 文件树 ────────────────────────────────────────────────────

export interface FileTreeNode {
  type: "directory" | "file";
  id: string;
  name: string;
  path: string;
  parent_id: string | null;
  size: number | null;
  mime_type: string | null;
  visibility?: "personal" | "project";
  owner_id?: string | null;
  owner_name?: string | null;
  shared_file_id?: string | null;
  shared_from_id?: string | null;
  children?: FileTreeNode[];
}

// ── 知识库索引状态 ────────────────────────────────────────────

export interface IndexStatusItem {
  file_id: string;
  file_name: string;
  mime_type: string | null;
  status: string;
  content_type: string;
  chunk_count: number;
  error_message: string | null;
}

// ── 记忆 ──────────────────────────────────────────────────────

export interface MemoryRecord {
  id: string;
  project_id: string;
  user_id: string;
  category: string;
  key: string;
  content: string;
  version: number;
  updated_at: string | null;
}

// ── 时间线 ────────────────────────────────────────────────────

export interface TimelineEvent {
  action: string;
  detail: { current?: string; target?: string; allowed?: string[] } | null;
  created_at: string | null;
  user_id: string | null;
}

export interface TimelineResponse {
  project_id: string;
  events: TimelineEvent[];
}
