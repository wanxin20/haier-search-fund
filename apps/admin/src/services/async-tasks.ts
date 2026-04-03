import api from "./api";
import type { AxiosResponse } from "axios";
import type { AsyncTaskRecord } from "../types/async-task";

/** 任务列表 */
export function listAsyncTasks(params: {
  status?: string;
  task_type?: string;
  offset?: number;
  limit?: number;
}): Promise<AxiosResponse<{ items: AsyncTaskRecord[]; total: number }>> {
  return api.get("/async-tasks", { params });
}

/** 任务详情 */
export function getAsyncTask(
  taskId: string
): Promise<AxiosResponse<AsyncTaskRecord>> {
  return api.get(`/async-tasks/${taskId}`);
}

/** 手动重试 */
export function retryAsyncTask(
  taskId: string
): Promise<AxiosResponse<AsyncTaskRecord>> {
  return api.post(`/async-tasks/${taskId}/retry`);
}

/** 取消任务 */
export function cancelAsyncTask(
  taskId: string
): Promise<AxiosResponse<AsyncTaskRecord>> {
  return api.post(`/async-tasks/${taskId}/cancel`);
}
