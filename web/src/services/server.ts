/**
 * HTTP client for the cloud server API (FastAPI backend, proxied via /api/).
 */

const API_BASE = "/api";

interface RequestOptions {
  token?: string;
  signal?: AbortSignal;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit & RequestOptions = {}
): Promise<T> {
  const { token, signal, ...fetchOptions } = options;

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...fetchOptions,
    headers,
    signal,
  });

  if (!response.ok) {
    const body = await response.text();
    throw new ApiError(response.status, body);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public body: string
  ) {
    super(`API Error ${status}: ${body}`);
    this.name = "ApiError";
  }
}

// ---- Auth ----

export interface LoginRequest {
  username: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: {
    id: string;
    username: string;
    email: string;
    role: string;
  };
}

export function login(data: LoginRequest): Promise<LoginResponse> {
  return apiFetch("/auth/login", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function refreshToken(token: string): Promise<LoginResponse> {
  return apiFetch("/auth/refresh", { method: "POST", token });
}

// ---- Projects / Workspaces ----

export interface ProjectDTO {
  id: string;
  name: string;
  description?: string;
  created_at: string;
  updated_at: string;
}

export function listProjects(opts: RequestOptions): Promise<ProjectDTO[]> {
  return apiFetch("/projects", opts);
}

export function createProject(
  data: { name: string; description?: string },
  opts: RequestOptions
): Promise<ProjectDTO> {
  return apiFetch("/projects", {
    method: "POST",
    body: JSON.stringify(data),
    ...opts,
  });
}

export function deleteProject(id: string, opts: RequestOptions): Promise<void> {
  return apiFetch(`/projects/${id}`, { method: "DELETE", ...opts });
}

// ---- Files ----

export interface FileNode {
  name: string;
  path: string;
  type: "file" | "directory";
  size?: number;
  children?: FileNode[];
}

export function listFiles(projectId: string, opts: RequestOptions): Promise<FileNode[]> {
  return apiFetch(`/projects/${projectId}/files`, opts);
}

export async function uploadFile(
  projectId: string,
  file: File,
  path: string,
  opts: RequestOptions
): Promise<{ path: string; size: number }> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("path", path);

  const headers: Record<string, string> = {};
  if (opts.token) {
    headers["Authorization"] = `Bearer ${opts.token}`;
  }

  const response = await fetch(`${API_BASE}/projects/${projectId}/files/upload`, {
    method: "POST",
    headers,
    body: formData,
    signal: opts.signal,
  });

  if (!response.ok) {
    throw new ApiError(response.status, await response.text());
  }

  return response.json();
}

// ---- Skills ----

export interface SkillDTO {
  id: string;
  name: string;
  description: string;
  category: string;
  enabled: boolean;
}

export function listSkills(opts: RequestOptions): Promise<SkillDTO[]> {
  return apiFetch("/skills", opts);
}

export function toggleSkill(
  id: string,
  enabled: boolean,
  opts: RequestOptions
): Promise<SkillDTO> {
  return apiFetch(`/skills/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ enabled }),
    ...opts,
  });
}

// ---- Knowledge Bases ----

export interface KnowledgeBaseDTO {
  id: string;
  name: string;
  document_count: number;
  created_at: string;
}

export function listKnowledgeBases(opts: RequestOptions): Promise<KnowledgeBaseDTO[]> {
  return apiFetch("/knowledge", opts);
}

// ---- Conversations ----

export interface ConversationDTO {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
  message_count: number;
}

export function listConversations(
  projectId: string,
  opts: RequestOptions
): Promise<ConversationDTO[]> {
  return apiFetch(`/projects/${projectId}/conversations`, opts);
}
