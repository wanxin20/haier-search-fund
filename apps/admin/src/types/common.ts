export interface PaginatedResponse<T> {
  items: T[];
  total: number;
}

export interface MessageResponse {
  detail: string;
}

export interface IdResponse {
  id: string;
  detail: string;
}

export interface ApiErrorResponse {
  code: string;
  message: string;
  detail?: Record<string, unknown>;
}
