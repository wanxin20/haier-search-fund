import api from "./api";
import type { AxiosResponse } from "axios";
import type { AnnRecord, AnnouncementRequest, MessageResponse } from "../types";

export function listAnnouncements(params: {
  active_only: boolean;
}): Promise<AxiosResponse<AnnRecord[]>> {
  return api.get("/admin/announcements", { params });
}

export function createAnnouncement(
  data: AnnouncementRequest
): Promise<AxiosResponse<AnnRecord>> {
  return api.post("/admin/announcements", data);
}

export function updateAnnouncement(
  id: string,
  data: Partial<AnnouncementRequest>
): Promise<AxiosResponse<AnnRecord>> {
  return api.put(`/admin/announcements/${id}`, data);
}

export function toggleAnnouncement(
  id: string
): Promise<AxiosResponse<AnnRecord>> {
  return api.patch(`/admin/announcements/${id}/toggle`);
}

export function deleteAnnouncement(
  id: string
): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/admin/announcements/${id}`);
}
