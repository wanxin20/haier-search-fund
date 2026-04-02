import api from "./api";
import type { AxiosResponse } from "axios";
import type { FileTreeNode } from "../types";

export function getFileTree(
  projectId: string
): Promise<AxiosResponse<FileTreeNode[]>> {
  return api.get(`/files/tree/${projectId}`);
}

export function shareFileToProject(
  fileId: string
): Promise<AxiosResponse<{ id: string; name: string; visibility: string; shared_from_id: string }>> {
  return api.post(`/files/${fileId}/share`);
}

export function deleteFile(
  itemId: string
): Promise<AxiosResponse<{ detail: string }>> {
  return api.delete(`/files/${itemId}`);
}
