import api from "./api";
import type { AxiosResponse } from "axios";
import type {
  PaginatedResponse,
  MessageResponse,
} from "../types";
import type {
  SkillRecord,
  SkillDetailRecord,
  SkillCreateRequest,
  SkillUpdateRequest,
  SkillReviewRequest,
  SkillFileRecord,
  SkillCategoryItem,
  SkillCategoryCreateRequest,
  SkillCategoryUpdateRequest,
  SkillVersionRecord,
  SkillVersionDetailRecord,
  PendingVersionSkillRecord,
} from "../types/skill";

/** 技能列表（支持 status/category 过滤） */
export function listSkills(params: {
  status?: string;
  category?: string;
  keyword?: string;
  offset?: number;
  limit?: number;
}): Promise<AxiosResponse<PaginatedResponse<SkillRecord>>> {
  return api.get("/skills", { params });
}

/** 我创建的技能 */
export function mySkills(params?: {
  offset?: number;
  limit?: number;
}): Promise<AxiosResponse<PaginatedResponse<SkillRecord>>> {
  return api.get("/skills/my", { params });
}

/** 分类列表 */
export function getCategories(includeInactive = false): Promise<
  AxiosResponse<{ categories: SkillCategoryItem[] }>
> {
  return api.get("/skills/categories", {
    params: includeInactive ? { include_inactive: true } : undefined,
  });
}

/** 创建分类 */
export function createCategory(
  data: SkillCategoryCreateRequest
): Promise<AxiosResponse<SkillCategoryItem>> {
  return api.post("/skills/categories", data);
}

/** 更新分类 */
export function updateCategory(
  categoryId: string,
  data: SkillCategoryUpdateRequest
): Promise<AxiosResponse<SkillCategoryItem>> {
  return api.patch(`/skills/categories/${categoryId}`, data);
}

/** 删除分类 */
export function deleteCategory(
  categoryId: string
): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/skills/categories/${categoryId}`);
}

/** 创建技能 */
export function createSkill(
  data: SkillCreateRequest
): Promise<AxiosResponse<SkillRecord>> {
  return api.post("/skills", data);
}

/** 技能详情 */
export function getSkill(
  skillId: string
): Promise<AxiosResponse<SkillDetailRecord>> {
  return api.get(`/skills/${skillId}`);
}

/** 更新技能 */
export function updateSkill(
  skillId: string,
  data: SkillUpdateRequest
): Promise<AxiosResponse<SkillRecord>> {
  return api.patch(`/skills/${skillId}`, data);
}

/** 删除技能 */
export function deleteSkill(
  skillId: string
): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/skills/${skillId}`);
}

/** 提交审核 */
export function submitSkill(
  skillId: string
): Promise<AxiosResponse<SkillRecord>> {
  return api.post(`/skills/${skillId}/submit`);
}

/** 审核技能 */
export function reviewSkill(
  skillId: string,
  data: SkillReviewRequest
): Promise<AxiosResponse<{ review_id: string; status: string }>> {
  return api.post(`/skills/${skillId}/review`, data);
}

/** 发布/重新上架 */
export function publishSkill(
  skillId: string
): Promise<AxiosResponse<SkillRecord>> {
  return api.post(`/skills/${skillId}/publish`);
}

/** 下架 */
export function archiveSkill(
  skillId: string
): Promise<AxiosResponse<SkillRecord>> {
  return api.post(`/skills/${skillId}/archive`);
}

/** 安装到项目 */
export function installSkill(
  skillId: string,
  projectId: string
): Promise<AxiosResponse<{ installation_id: string; installed_version: string }>> {
  return api.post(`/skills/${skillId}/install`, { project_id: projectId });
}

/** 预览 SKILL.md */
export function previewSkillMd(
  skillId: string
): Promise<AxiosResponse<{ markdown: string }>> {
  return api.get(`/skills/${skillId}/preview`);
}

/** 下载技能 zip（返回 blob） */
export function downloadSkill(skillId: string): Promise<AxiosResponse<Blob>> {
  return api.get(`/skills/${skillId}/download`, { responseType: "blob" });
}

/** 上传附件 */
export function uploadSkillFile(
  skillId: string,
  fileType: string,
  filePath: string,
  file: File
): Promise<AxiosResponse<SkillFileRecord>> {
  const form = new FormData();
  form.append("file", file);
  return api.post(`/skills/${skillId}/files`, form, {
    params: { file_type: fileType, file_path: filePath },
    headers: { "Content-Type": "multipart/form-data" },
  });
}

/** 删除附件 */
export function deleteSkillFile(
  skillId: string,
  fileId: string
): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/skills/${skillId}/files/${fileId}`);
}

/** 重新生成工作流时间线 */
export function regenerateTimeline(
  skillId: string
): Promise<AxiosResponse<SkillDetailRecord>> {
  return api.post(`/skills/${skillId}/regenerate-timeline`);
}

/** 上传标准格式压缩包导入技能 */
export function uploadSkillArchive(
  file: File
): Promise<AxiosResponse<SkillRecord>> {
  const form = new FormData();
  form.append("file", file);
  return api.post("/skills/upload-archive", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
}

/** 上传压缩包提交新版本审核 */
export function uploadNewVersion(
  skillId: string,
  file: File
): Promise<AxiosResponse<SkillVersionDetailRecord>> {
  const form = new FormData();
  form.append("file", file);
  return api.post(`/skills/${skillId}/versions/upload`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
}

/** 审核通过新版本 */
export function approveVersion(
  skillId: string,
  versionId: string,
  comment?: string
): Promise<AxiosResponse<SkillDetailRecord>> {
  return api.post(`/skills/${skillId}/versions/${versionId}/approve`, { comment });
}

/** 回退到历史版本（管理员） */
export function restoreVersion(
  skillId: string,
  versionId: string
): Promise<AxiosResponse<SkillDetailRecord>> {
  return api.post(`/skills/${skillId}/versions/${versionId}/restore`);
}

/** 驳回新版本 */
export function rejectVersion(
  skillId: string,
  versionId: string,
  comment?: string
): Promise<AxiosResponse<SkillVersionDetailRecord>> {
  return api.post(`/skills/${skillId}/versions/${versionId}/reject`, { comment });
}

/** 撤回待审核版本 */
export function withdrawVersion(
  skillId: string,
  versionId: string
): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/skills/${skillId}/versions/${versionId}`);
}

/** 技能版本历史列表 */
export function listSkillVersions(
  skillId: string
): Promise<AxiosResponse<{ items: SkillVersionRecord[]; current_version: string }>> {
  return api.get(`/skills/${skillId}/versions`);
}

/** 查看版本详情 */
export function getSkillVersion(
  skillId: string,
  versionId: string
): Promise<AxiosResponse<SkillVersionDetailRecord>> {
  return api.get(`/skills/${skillId}/versions/${versionId}`);
}

/** 查询含待审核新版本的技能列表（管理员） */
export function listPendingVersionSkills(): Promise<
  AxiosResponse<{ items: PendingVersionSkillRecord[]; total: number }>
> {
  return api.get("/skills/pending-versions");
}
