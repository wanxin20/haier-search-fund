import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuthStore } from "../stores/auth";
import { useProjectStore } from "../stores/project";
import {
  listProjects,
  createProject,
  deleteProject,
  type ProjectDTO,
} from "../services/server";

export function useProjects() {
  const token = useAuthStore((s) => s.token);

  return useQuery({
    queryKey: ["projects"],
    queryFn: () => listProjects({ token: token ?? undefined }),
    enabled: !!token,
  });
}

export function useCreateProject() {
  const token = useAuthStore((s) => s.token);
  const queryClient = useQueryClient();
  const addProject = useProjectStore((s) => s.addProject);

  return useMutation({
    mutationFn: (data: { name: string; description?: string }) =>
      createProject(data, { token: token ?? undefined }),
    onSuccess: (project: ProjectDTO) => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      addProject({
        id: project.id,
        name: project.name,
        description: project.description,
        createdAt: project.created_at,
        updatedAt: project.updated_at,
      });
    },
  });
}

export function useDeleteProject() {
  const token = useAuthStore((s) => s.token);
  const queryClient = useQueryClient();
  const removeProject = useProjectStore((s) => s.removeProject);

  return useMutation({
    mutationFn: (id: string) => deleteProject(id, { token: token ?? undefined }),
    onSuccess: (_data, id) => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      removeProject(id);
    },
  });
}
