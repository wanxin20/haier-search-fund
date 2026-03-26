export interface SkillRecord {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  version: string;
  author_id: string;
  status: string;
  downloads: number;
  is_public?: boolean;
  created_at: string | null;
}

export interface SkillReviewRequest {
  approved: boolean;
  comment?: string;
}
