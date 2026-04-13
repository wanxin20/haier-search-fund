export interface WfRecord {
  id: string;
  user_id: string | null;
  user_name: string | null;
  name: string;
  description: string | null;
  trigger_type: string;
  status: string;
  run_count: number;
  last_run_at?: string | null;
  created_at: string | null;
}

export interface WfStep {
  id?: string | null;
  name: string;
  action: string;
  params?: Record<string, string> | null;
  system_prompt?: string | null;
  model?: string | null;
  tools?: string[] | null;
  mcp_servers?: string[] | null;
  skills?: string[] | null;
  max_turns?: number | null;
}

export interface WfTriggerConfig {
  cron?: string | null;
  event_type?: string | null;
}

export interface WfDetail extends WfRecord {
  trigger_config: WfTriggerConfig | null;
  steps: WfStep[] | null;
}
