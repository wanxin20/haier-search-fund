import { useState, useEffect, useCallback } from 'react';
import { getProjects, createProject, deleteProject, type Project } from '../lib/cloud-api';

interface ProjectsState {
  loading: boolean;
  projects: Project[];
  activeProject: Project | null;
  error: string | null;
}

export function useProjects() {
  const [state, setState] = useState<ProjectsState>({
    loading: true,
    projects: [],
    activeProject: null,
    error: null,
  });

  const refresh = useCallback(async () => {
    setState(s => ({ ...s, loading: true }));
    try {
      const projects = await getProjects();
      setState(s => ({
        ...s,
        loading: false,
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

  const addProject = useCallback(async (name: string, description?: string) => {
    const project = await createProject({ name, description });
    setState(s => ({
      ...s,
      projects: [...s.projects, project],
      activeProject: project,
    }));
    refresh();
    return project;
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

  return { ...state, refresh, selectProject, addProject, removeProject };
}
