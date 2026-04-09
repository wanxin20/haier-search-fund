// ── Cloud Skills ──

import { jsonGetList, jsonGet, jsonPost, cloudFetch, cloudHeaders, cloudToken } from '../cloud-api';

export interface CloudSkill {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  version: string;
  author_id: string;
  status: string;
  category: string | null;
  downloads: number;
  is_public: boolean;
}

export interface SkillTimelineStep {
  step: number;
  title: string;
}

export interface SkillFile {
  id: string;
  file_type: string;
  file_path: string;
  file_name: string;
  content: string | null;
  mime_type: string | null;
  size: number;
  created_at: string | null;
}

export interface SkillDetail extends CloudSkill {
  content: string;
  license: string | null;
  compatibility: string | null;
  allowed_tools: string | null;
  tags: string[] | null;
  created_at: string | null;
  workflow_timeline: SkillTimelineStep[];
  files: SkillFile[];
}

export interface CloudSkillCategory {
  id: string;
  code: string;
  label: string;
  sort_order: number;
  is_active: boolean;
}

export async function getCloudSkills(category?: string): Promise<CloudSkill[]> {
  const params = new URLSearchParams({ status: 'published' });
  if (category) params.set('category', category);
  return jsonGetList(`/api/skills?${params.toString()}`);
}

export async function getCloudCategories(): Promise<CloudSkillCategory[]> {
  const data = await jsonGet<{ categories: CloudSkillCategory[] }>('/api/skills/categories');
  return data.categories;
}

export async function getSkillDetail(id: string): Promise<SkillDetail> {
  return jsonGet(`/api/skills/${id}`);
}

export async function installSkill(skillId: string, projectId: string): Promise<unknown> {
  return jsonPost(`/api/skills/${skillId}/install`, { project_id: projectId });
}

export async function downloadSkillZip(skillId: string): Promise<Blob> {
  const res = await cloudFetch(`/api/skills/${skillId}/download`, { headers: cloudHeaders() });
  if (!res.ok) throw new Error(`下载失败: ${res.status} ${res.statusText}`);
  return res.blob();
}

/** 上传压缩包导入技能（草稿状态） */
export async function uploadSkillArchive(file: File): Promise<CloudSkill> {
  const form = new FormData();
  form.append('file', file);
  const token = cloudToken();
  const res = await cloudFetch('/api/skills/upload-archive', {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    throw new Error(err?.message || `上传失败: ${res.status}`);
  }
  return res.json();
}

/** 提交技能审核 */
export async function submitSkillForReview(skillId: string): Promise<CloudSkill> {
  return jsonPost(`/api/skills/${skillId}/submit`, {});
}

// ── Client Config ──

export interface ClientConfig {
  announcements: Array<{ id: string; title: string; content: string }>;
  force_logout: boolean;
  skill_updates: Record<string, string>;
}

export async function getClientConfig(): Promise<ClientConfig> {
  return jsonGet('/api/config');
}
