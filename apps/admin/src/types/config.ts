export interface ConfigRecord {
  id: string;
  key: string;
  value: string | number | boolean | Record<string, unknown> | null;
  description: string | null;
  category: string;
}

export interface ConfigUpdateRequest {
  value: string | number | boolean | Record<string, unknown> | null;
}
