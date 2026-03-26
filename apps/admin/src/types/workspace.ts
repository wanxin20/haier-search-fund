export interface WsRecord {
  id: string;
  name: string;
  description: string | null;
  owner_id: string;
  created_at: string | null;
  updated_at?: string | null;
}
