export interface ProjectRecord {
  id: string;
  name: string;
  description: string | null;
  workspace_id: string;
  owner_id: string | null;
  stage: string;
  priority: string;
  created_at: string | null;
  updated_at?: string | null;
}

export interface StageUpdateRequest {
  stage: string;
}
