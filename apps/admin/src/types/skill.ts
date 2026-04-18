/** 技能列表项 */
export interface SkillRecord {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  version: string;
  author_id: string;
  status: string;
  category: string | null;
  tags: string[] | null;
  downloads: number;
  is_public: boolean;
  sort_order: number;
  created_at: string | null;
}

/** 技能附件（含文本内容） */
export interface SkillFileRecord {
  id: string;
  file_type: string;
  file_path: string;
  file_name: string;
  content: string | null;
  mime_type: string | null;
  size: number;
  created_at: string | null;
}

/** 审核记录 */
export interface SkillReviewRecord {
  id: string;
  reviewer_id: string;
  status: string;
  comment: string | null;
  created_at: string | null;
}

/** 工作流时间线步骤 */
export interface WorkflowTimelineStep {
  step: number;
  title: string;
}

/** 技能详情（含 content、附件、审核历史、工作流时间线） */
export interface SkillDetailRecord extends SkillRecord {
  content: string;
  license: string | null;
  compatibility: string | null;
  allowed_tools: string | null;
  workflow_timeline: WorkflowTimelineStep[];
  files: SkillFileRecord[];
  reviews: SkillReviewRecord[];
}

/** 创建技能请求 */
export interface SkillCreateRequest {
  name: string;
  slug: string;
  description?: string;
  content?: string;
  category?: string;
  tags?: string[];
  version?: string;
  license?: string;
  compatibility?: string;
  allowed_tools?: string;
  sort_order?: number;
}

/** 更新技能请求 */
export interface SkillUpdateRequest {
  name?: string;
  description?: string;
  content?: string;
  category?: string;
  tags?: string[];
  version?: string;
  license?: string;
  compatibility?: string;
  allowed_tools?: string;
  sort_order?: number;
  workflow_timeline?: WorkflowTimelineStep[];
}

/** 审核请求 */
export interface SkillReviewRequest {
  approved: boolean;
  comment?: string;
}

/** 分类项 */
export interface SkillCategoryItem {
  id?: string;
  code: string;
  label: string;
  sort_order?: number;
  is_active?: boolean;
}

/** 创建分类请求 */
export interface SkillCategoryCreateRequest {
  code: string;
  label: string;
  sort_order?: number;
}

/** 含待审核版本的技能摘要 */
export interface PendingVersionSkillRecord {
  id: string;
  name: string;
  slug: string;
  version: string;
  category: string | null;
  author_id: string;
  pending_version_id: string;
  pending_version: string;
  pending_created_at: string | null;
}

/** 更新分类请求 */
export interface SkillCategoryUpdateRequest {
  code?: string;
  label?: string;
  sort_order?: number;
  is_active?: boolean;
}

/** 版本附件 */
export interface SkillVersionFileRecord {
  id: string;
  file_type: string;
  file_path: string;
  file_name: string;
  content: string | null;
  mime_type: string | null;
  size: number;
}

/** 版本列表项 */
export interface SkillVersionRecord {
  id: string;
  version: string;
  description: string | null;
  status: string;
  is_current: boolean;
  file_count: number;
  reviewer_id: string | null;
  review_comment: string | null;
  reviewed_at: string | null;
  published_at: string | null;
  created_at: string | null;
}

/** 版本详情 */
export interface SkillVersionDetailRecord {
  id: string;
  skill_id: string;
  version: string;
  content: string;
  description: string | null;
  license: string | null;
  compatibility: string | null;
  allowed_tools: string | null;
  category: string | null;
  tags: string[] | null;
  workflow_timeline: WorkflowTimelineStep[];
  status: string;
  files: SkillVersionFileRecord[];
  reviewer_id: string | null;
  review_comment: string | null;
  reviewed_at: string | null;
  published_at: string | null;
  created_at: string | null;
}
