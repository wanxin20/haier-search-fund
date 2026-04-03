/** 异步任务记录 */
export interface AsyncTaskRecord {
  id: string;
  task_type: string;
  payload: Record<string, unknown>;
  status: string;
  priority: number;
  retry_count: number;
  max_retries: number;
  run_after: string | null;
  locked_by: string | null;
  locked_at: string | null;
  result: Record<string, unknown> | null;
  error: string | null;
  created_at: string | null;
  started_at: string | null;
  completed_at: string | null;
}
