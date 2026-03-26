import api from "./api";
import type { AxiosResponse } from "axios";
import type { PaginatedResponse, SkillRecord } from "../types";

export function listSkills(params: {
  status?: string;
  limit: number;
}): Promise<AxiosResponse<PaginatedResponse<SkillRecord>>> {
  return api.get("/skills", { params });
}

export function reviewSkill(
  skillId: string,
  data: { approved: boolean; comment: string }
): Promise<AxiosResponse<{ review_id: string; status: string }>> {
  return api.post(`/skills/${skillId}/review`, data);
}

export function publishSkill(
  skillId: string
): Promise<AxiosResponse<SkillRecord>> {
  return api.post(`/skills/${skillId}/publish`);
}

export function archiveSkill(
  skillId: string
): Promise<AxiosResponse<SkillRecord>> {
  return api.post(`/skills/${skillId}/archive`);
}
