// ── VFS (Virtual File System) ──

import { cloudFetch, cloudHeaders, cloudToken, cloudBaseUrl, jsonGet, jsonPost, jsonPut, jsonDelete } from '../cloud-api';

export interface VFSNode {
  type: 'directory' | 'file';
  id: string;
  name: string;
  path: string;
  parent_id: string | null;
  size: number | null;
  mime_type: string | null;
  visibility: string | null;
  owner_id: string | null;
  shared_file_id: string | null;
  shared_from_id: string | null;
}

/** 获取项目的完整文件目录树 */
export async function getFileTree(projectId: string): Promise<VFSNode[]> {
  return jsonGet(`/api/files/tree/${projectId}`);
}

/** 创建虚拟文件夹 */
export async function createDirectory(projectId: string, name: string, parentId?: string): Promise<VFSNode> {
  return jsonPost('/api/files/directory', {
    project_id: projectId,
    name,
    ...(parentId && { parent_id: parentId }),
  });
}

/** 上传文件到云端 VFS */
export async function uploadFileVFS(
  projectId: string,
  file: File,
  directoryId?: string,
  onProgress?: (pct: number) => void,
  visibility: 'personal' | 'project' = 'project',
): Promise<VFSNode> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const base = cloudBaseUrl();
    if (!base) { reject(new Error('未连接到云端服务器')); return; }

    const url = new URL(`${base}/api/files/upload`);
    url.searchParams.set('project_id', projectId);
    url.searchParams.set('visibility', visibility);
    if (directoryId) url.searchParams.set('directory_id', directoryId);

    xhr.open('POST', url.toString());

    const token = cloudToken();
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);

    if (onProgress) {
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
      };
    }

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        reject(new Error(`上传失败: ${xhr.status}`));
      }
    };
    xhr.onerror = () => reject(new Error('上传网络错误'));

    const form = new FormData();
    form.append('file', file);
    xhr.send(form);
  });
}

/** 获取文件下载地址（供 agent 系统提示引用） */
export function getFileDownloadUrl(fileId: string): string {
  return `${cloudBaseUrl()}/api/files/${fileId}/download`;
}

/** 下载文件 */
export async function downloadFileVFS(fileId: string): Promise<Blob> {
  const res = await cloudFetch(`/api/files/${fileId}/download`, { headers: cloudHeaders() });
  if (!res.ok) throw new Error(`下载失败: ${res.status}`);
  return res.blob();
}

/** 删除文件 */
export async function deleteFileVFS(fileId: string): Promise<{ detail: string }> {
  return jsonDelete(`/api/files/${fileId}`);
}

/** 将个人文件共享到项目 */
export async function shareFileToProject(fileId: string): Promise<VFSNode> {
  return jsonPost(`/api/files/${fileId}/share`, {});
}

export interface VFSMoveResult {
  id: string;
  name: string;
  path: string;
  directory_id: string | null;
}

/** 移动文件到目标目录（null 表示移到根目录） */
export async function moveFileVFS(fileId: string, directoryId: string | null): Promise<VFSMoveResult> {
  return jsonPut(`/api/files/${fileId}/move`, { directory_id: directoryId });
}

/** 手动索引文���到知识库 */
export async function indexFileVFS(fileId: string, projectId: string): Promise<{ detail: string }> {
  const res = await cloudFetch(`/api/knowledge/index/${fileId}?project_id=${projectId}`, {
    method: 'POST',
    headers: cloudHeaders(),
  });
  if (!res.ok) throw new Error(`索引失败: ${res.status}`);
  return res.json();
}
