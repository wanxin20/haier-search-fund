import { useState, useEffect, useCallback } from 'react';
import { getProjects, getWorkspaces, createProject, createWorkspace, deleteProject, deleteWorkspace, type Project, type Workspace } from '../lib/cloud-api';

interface ProjectsState {
  loading: boolean;
  workspaces: Workspace[];
  projects: Project[];
  activeProject: Project | null;
  error: string | null;
}

export function useProjects() {
  const [state, setState] = useState<ProjectsState>({
    loading: true,
    workspaces: [],
    projects: [],
    activeProject: null,
    error: null,
  });

  const refresh = useCallback(async () => {
    setState(s => ({ ...s, loading: true }));
    try {
      const [workspaces, projects] = await Promise.all([
        getWorkspaces(),
        getProjects(),
      ]);

      setState(s => ({
        ...s,
        loading: false,
        workspaces,
        projects,
        activeProject: s.activeProject
          ? projects.find(p => p.id === s.activeProject!.id) ?? projects[0] ?? null
          : projects[0] ?? null,
        error: null,
      }));
    } catch (e) {
      setState(s => ({ ...s, loading: false, error: String(e) }));
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const selectProject = useCallback((project: Project) => {
    setState(s => ({ ...s, activeProject: project }));
  }, []);

  // 乐观更新：操作成功后直接更新本地状态，后台静默 refresh 保持一致性

  const addProject = useCallback(async (workspaceId: string, name: string, description?: string) => {
    const project = await createProject({ workspace_id: workspaceId, name, description });
    // 立即更新 UI
    setState(s => ({
      ...s,
      projects: [...s.projects, project],
      activeProject: project,
    }));
    // 后台同步（不阻塞 UI）
    refresh();
    return project;
  }, [refresh]);

  const addWorkspace = useCallback(async (name: string, description?: string) => {
    const ws = await createWorkspace({ name, description });
    setState(s => ({
      ...s,
      workspaces: [...s.workspaces, ws],
    }));
    refresh();
    return ws;
  }, [refresh]);

  const removeProject = useCallback(async (projectId: string) => {
    await deleteProject(projectId);
    setState(s => ({
      ...s,
      projects: s.projects.filter(p => p.id !== projectId),
      activeProject: s.activeProject?.id === projectId
        ? s.projects.find(p => p.id !== projectId) ?? null
        : s.activeProject,
    }));
    refresh();
  }, [refresh]);

  const removeWorkspace = useCallback(async (workspaceId: string) => {
    await deleteWorkspace(workspaceId);
    setState(s => ({
      ...s,
      workspaces: s.workspaces.filter(w => w.id !== workspaceId),
      projects: s.projects.filter(p => p.workspace_id !== workspaceId),
      activeProject: s.activeProject?.workspace_id === workspaceId
        ? s.projects.find(p => p.workspace_id !== workspaceId) ?? null
        : s.activeProject,
    }));
    refresh();
  }, [refresh]);

  return { ...state, refresh, selectProject, addProject, addWorkspace, removeProject, removeWorkspace };
}
