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

/** 更新分类请求 */
export interface SkillCategoryUpdateRequest {
  code?: string;
  label?: string;
  sort_order?: number;
  is_active?: boolean;
}
