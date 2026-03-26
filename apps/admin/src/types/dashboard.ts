export interface RecentAudit {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  created_at: string | null;
}

export interface DashboardData {
  users: number;
  workspaces: number;
  projects: number;
  projects_by_stage: Record<string, number>;
  files: number;
  skills: number;
  skills_by_status: Record<string, number>;
  memories: number;
  workflows: number;
  recent_audits: RecentAudit[];
}
