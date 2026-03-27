import api from "./api";
import type { AxiosResponse } from "axios";
import type { FileTreeNode } from "../types";

export function getFileTree(
  projectId: string
): Promise<AxiosResponse<FileTreeNode[]>> {
  return api.get(`/files/tree/${projectId}`);
}
