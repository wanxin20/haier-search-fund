export interface AnnRecord {
  id: string;
  title: string;
  content: string;
  category: string;
  is_active: boolean;
  author_id?: string;
  created_at: string | null;
  updated_at?: string | null;
}

export interface AnnouncementRequest {
  title: string;
  content: string;
  category: string;
}
