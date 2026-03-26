import { ChevronDown, Plus, FolderOpen } from 'lucide-react';
import { useState } from 'react';
import { Button } from './ui/button';
import type { Project, Workspace } from '../lib/cloud-api';

interface Props {
  projects: Project[];
  workspaces: Workspace[];
  activeProject: Project | null;
  onSelect: (project: Project) => void;
  onAdd: (workspaceId: string, name: string) => Promise<unknown>;
}

export default function ProjectSelector({ projects, workspaces, activeProject, onSelect, onAdd }: Props) {
  const [open, setOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const [newName, setNewName] = useState('');

  const handleAdd = async () => {
    if (!newName.trim() || workspaces.length === 0) return;
    await onAdd(workspaces[0].id, newName.trim());
    setNewName('');
    setAdding(false);
  };

  const stageLabels: Record<string, string> = {
    draft: '草稿',
    research: '立项调研',
    screening: '初筛通过',
    due_diligence: '深度尽调',
    investment_review: '投决会审',
    signing: '签约交割',
    post_investment: '投后管理',
  };

  return (
    <div className="relative">
      <Button
        variant="ghost"
        size="sm"
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 max-w-[220px]"
      >
        <FolderOpen className="h-4 w-4 shrink-0" />
        <span className="truncate">{activeProject?.name ?? '选择项目'}</span>
        {activeProject?.stage && (
          <span className="text-xs text-muted-foreground">
            {stageLabels[activeProject.stage] ?? activeProject.stage}
          </span>
        )}
        <ChevronDown className="h-3 w-3 shrink-0" />
      </Button>

      {open && (
        <div className="absolute top-full left-0 z-50 mt-1 w-72 rounded-md border bg-popover p-2 shadow-md">
          <div className="max-h-64 overflow-y-auto space-y-1">
            {projects.map(p => (
              <button
                key={p.id}
                onClick={() => { onSelect(p); setOpen(false); }}
                className={`w-full text-left px-3 py-2 rounded-sm text-sm hover:bg-accent flex items-center justify-between ${
                  p.id === activeProject?.id ? 'bg-accent' : ''
                }`}
              >
                <span className="truncate">{p.name}</span>
                <span className="text-xs text-muted-foreground ml-2 shrink-0">
                  {stageLabels[p.stage] ?? p.stage}
                </span>
              </button>
            ))}
          </div>

          <div className="border-t mt-2 pt-2">
            {adding ? (
              <div className="flex gap-2">
                <input
                  className="flex-1 rounded border px-2 py-1 text-sm bg-background"
                  placeholder="项目名称"
                  value={newName}
                  onChange={e => setNewName(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && handleAdd()}
                  autoFocus
                />
                <Button size="sm" onClick={handleAdd}>创建</Button>
              </div>
            ) : (
              <button
                onClick={() => setAdding(true)}
                className="w-full text-left px-3 py-2 rounded-sm text-sm hover:bg-accent flex items-center gap-2 text-muted-foreground"
              >
                <Plus className="h-3 w-3" /> 新建项目
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
