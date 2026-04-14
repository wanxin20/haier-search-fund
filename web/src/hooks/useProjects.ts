import { useState, useEffect, useCallback } from 'react';
import { getProjects, createProject, deleteProject, type Project } from '../lib/cloud-api';
import { useGlobalToast } from '../components/GlobalToast';

const ACTIVE_PROJECT_KEY = 'haier-active-project-id';

interface ProjectsState {
  loading: boolean;
  projects: Project[];
  activeProject: Project | null;
  error: string | null;
}

export function useProjects() {
  const toast = useGlobalToast();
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
      setState(s => {
        let active: Project | null = null;
        if (s.activeProject) {
          // 已有选中项目，刷新后保持
          active = projects.find(p => p.id === s.activeProject!.id) ?? null;
        }
        if (!active) {
          // 首次加载或项目已删除：尝试从 localStorage 恢复
          const savedId = localStorage.getItem(ACTIVE_PROJECT_KEY);
          if (savedId) {
            active = projects.find(p => p.id === savedId) ?? null;
          }
        }
        if (!active) {
          active = projects[0] ?? null;
        }
        return { ...s, loading: false, projects, activeProject: active, error: null };
      });
    } catch (e) {
      setState(s => ({ ...s, loading: false, error: String(e) }));
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const selectProject = useCallback((project: Project) => {
    localStorage.setItem(ACTIVE_PROJECT_KEY, project.id);
    setState(s => ({ ...s, activeProject: project }));
  }, []);

  const addProject = useCallback(async (name: string, description?: string) => {
    try {
      const project = await createProject({ name, description });
      localStorage.setItem(ACTIVE_PROJECT_KEY, project.id);
      setState(s => ({
        ...s,
        projects: [...s.projects, project],
        activeProject: project,
      }));
      refresh();
      toast(`项目「${name}」已创建`);
      return project;
    } catch (e) {
      const msg = e instanceof Error && e.message ? e.message : '创建项目失败';
      toast(msg, 'error');
      throw e;
    }
  }, [refresh, toast]);

  const removeProject = useCallback(async (projectId: string) => {
    try {
      await deleteProject(projectId);
      let nextActiveId: string | null = null;
      setState(s => {
        const remaining = s.projects.filter(p => p.id !== projectId);
        const nextActive = s.activeProject?.id === projectId
          ? remaining[0] ?? null
          : s.activeProject;
        nextActiveId = nextActive?.id ?? null;
        return { ...s, projects: remaining, activeProject: nextActive };
      });
      if (nextActiveId) {
        localStorage.setItem(ACTIVE_PROJECT_KEY, nextActiveId);
      } else {
        localStorage.removeItem(ACTIVE_PROJECT_KEY);
      }
      refresh();
      toast('项目已删除');
    } catch (e) {
      const msg = e instanceof Error && e.message ? e.message : '删除项目失败';
      toast(msg, 'error');
    }
  }, [refresh, toast]);

  return { ...state, refresh, selectProject, addProject, removeProject };
}
