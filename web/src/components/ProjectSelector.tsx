import { ChevronDown, Plus, FolderOpen, Trash2 } from 'lucide-react';
import { useRef, useState, useCallback } from 'react';
import { Button } from './ui/button';
import { useConfirm } from './ConfirmDialog';
import { useClickOutside } from '../hooks/useClickOutside';
import type { Project } from '../lib/cloud-api';
import stages from '../../../shared/schemas/project_stages.json';

const CAN_MANAGE_ROLES = new Set(['super_admin', 'admin', 'group_leader']);

const STAGE_LABELS: Record<string, string> = Object.fromEntries(
  stages['x-stages'].ordered_stages.map(s => [s.code, s.label])
);

interface Props {
  projects: Project[];
  activeProject: Project | null;
  userRole: string;
  onSelect: (project: Project) => void;
  onAdd: (name: string) => Promise<unknown>;
  onDeleteProject: (projectId: string) => Promise<void>;
}

export default function ProjectSelector({
  projects, activeProject, userRole,
  onSelect, onAdd, onDeleteProject,
}: Props) {
  const [open, setOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const [newName, setNewName] = useState('');
  const confirm = useConfirm();

  const containerRef = useClickOutside<HTMLDivElement>(() => setOpen(false), open);
  const canManage = CAN_MANAGE_ROLES.has(userRole);

  const handleAdd = async () => {
    if (!newName.trim()) return;
    try {
      await onAdd(newName.trim());
      setNewName('');
      setAdding(false);
    } catch { /* toast 由 useProjects 处理 */ }
  };

  const handleDelete = async (p: Project, e: React.MouseEvent) => {
    e.stopPropagation();
    const ok = await confirm({
      title: '删除项目',
      description: `确定要删除「${p.name}」吗？项目下所有数据将被清除。`,
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (ok) {
      try { await onDeleteProject(p.id); } catch { /* toast 由 useProjects 处理 */ }
    }
  };

  return (
    <div className="relative w-full" ref={containerRef}>
      <Button variant="ghost" size="sm" onClick={() => setOpen(!open)} className="flex items-center gap-2 max-w-[220px]">
        <FolderOpen className="h-5 w-5 text-indigo-400 shrink-0" />
        <span className="truncate text-lg font-semibold text-zinc-100">{activeProject ? activeProject.name : '选择项目'}</span>
        {activeProject?.stage && (
          <span className="text-[10px] text-muted-foreground shrink-0">
            {STAGE_LABELS[activeProject.stage] ?? activeProject.stage}
          </span>
        )}
        <ChevronDown className="h-3 w-3 shrink-0" />
      </Button>

      {/* 弹出层宽度跟随 LeftPane：w-full 占满 relative 父容器；max-w-72 保持原 288px 上限；min-w 保证窄时仍可用 */}
      {open && (
        <div className="absolute top-full left-0 z-50 mt-1 w-full max-w-72 min-w-[200px] rounded-md border bg-popover shadow-md">
          <div className="max-h-72 overflow-y-auto p-1">
            {projects.length === 0 && !canManage && (
              <div className="px-3 py-6 text-sm text-muted-foreground text-center">
                <FolderOpen className="h-8 w-8 mx-auto mb-2 opacity-30" />
                <p>暂无可用项目</p>
                <p className="text-xs mt-1">请联系组长将你加入项目</p>
              </div>
            )}

            {projects.map(p => (
              <div key={p.id} className="flex items-center group">
                <button
                  onClick={() => { onSelect(p); setOpen(false); }}
                  className={`flex-1 text-left px-3 py-2 rounded-sm text-sm hover:bg-accent flex items-center justify-between ${
                    p.id === activeProject?.id ? 'bg-accent' : ''
                  }`}
                >
                  <span className="truncate">{p.name}</span>
                  <span className="text-[10px] text-muted-foreground ml-2 shrink-0">
                    {STAGE_LABELS[p.stage] ?? p.stage}
                  </span>
                </button>
                {canManage && (
                  <button
                    onClick={(e) => handleDelete(p, e)}
                    className="p-1 rounded text-zinc-500 hover:text-red-400 hover:bg-red-500/10 opacity-0 group-hover:opacity-100 transition-opacity shrink-0"
                    title="删除项目"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                )}
              </div>
            ))}

            {/* 新建项目 */}
            {canManage && (
              adding ? (
                <div className="flex gap-1 p-2 border-t border-border mt-1">
                  <input
                    className="flex-1 rounded border px-2 py-1.5 text-xs bg-background min-w-0"
                    placeholder="项目名称"
                    value={newName}
                    onChange={e => setNewName(e.target.value)}
                    onKeyDown={e => {
                      if (e.key === 'Enter') handleAdd();
                      if (e.key === 'Escape') { setAdding(false); setNewName(''); }
                    }}
                    autoFocus
                  />
                  <Button size="sm" className="h-8 text-xs px-3" onClick={handleAdd}>创建</Button>
                </div>
              ) : (
                <div className="border-t border-border mt-1 pt-1">
                  <button
                    onClick={() => { setAdding(true); setNewName(''); }}
                    className="w-full text-left px-2 py-1.5 rounded-sm text-xs hover:bg-accent flex items-center gap-1 text-muted-foreground"
                  >
                    <Plus className="h-3 w-3" /> 新建项目
                  </button>
                </div>
              )
            )}
          </div>
        </div>
      )}
    </div>
  );
}
