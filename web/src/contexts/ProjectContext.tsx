import { createContext, useContext, type ReactNode } from 'react';
import { useProjects } from '../hooks/useProjects';
import type { Project, Workspace } from '../lib/cloud-api';

interface ProjectContextValue {
  loading: boolean;
  workspaces: Workspace[];
  projects: Project[];
  activeProject: Project | null;
  error: string | null;
  selectProject: (project: Project) => void;
  addProject: (workspaceId: string, name: string, description?: string) => Promise<Project>;
  addWorkspace: (name: string, description?: string) => Promise<Workspace>;
  removeProject: (projectId: string) => Promise<void>;
  removeWorkspace: (workspaceId: string) => Promise<void>;
  refresh: () => Promise<void>;
}

const ProjectContext = createContext<ProjectContextValue | null>(null);

export function ProjectProvider({ children }: { children: ReactNode }) {
  const projects = useProjects();
  return <ProjectContext.Provider value={projects}>{children}</ProjectContext.Provider>;
}

export function useProjectContext(): ProjectContextValue {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error('useProjectContext must be inside ProjectProvider');
  return ctx;
}
