export interface WfRecord {
  id: string;
  project_id: string;
  name: string;
  description: string | null;
  trigger_type: string;
  status: string;
  run_count: number;
  last_run_at?: string | null;
  created_at: string | null;
}
