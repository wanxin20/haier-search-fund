import { useState, useEffect, useCallback } from 'react';
import { getProjects, getWorkspaces, createProject, createWorkspace, type Project, type Workspace } from '../lib/cloud-api';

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
      let [workspaces, projects] = await Promise.all([
        getWorkspaces(),
        getProjects(),
      ]);

      // 全新用户没有 workspace 时自动创建默认工作空间
      if (workspaces.length === 0) {
        const ws = await createWorkspace({ name: '默认工作空间' });
        workspaces = [ws];
      }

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

  const addProject = useCallback(async (workspaceId: string, name: string, description?: string) => {
    const project = await createProject({ workspace_id: workspaceId, name, description });
    await refresh();
    setState(s => ({ ...s, activeProject: project }));
    return project;
  }, [refresh]);

  return { ...state, refresh, selectProject, addProject };
}
