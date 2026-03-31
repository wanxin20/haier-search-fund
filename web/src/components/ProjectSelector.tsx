import { ChevronDown, ChevronRight, Plus, FolderOpen, Building2, Users, Trash2 } from 'lucide-react';
import { useRef, useState, useMemo, useCallback } from 'react';
import { Button } from './ui/button';
import { useConfirm } from './ConfirmDialog';
import { useClickOutside } from '../hooks/useClickOutside';
import type { Project, Workspace } from '../lib/cloud-api';
import stages from '../../../shared/schemas/project_stages.json';

// 组长及以上可创建工作空间和项目
const CAN_MANAGE_ROLES = new Set(['super_admin', 'admin', 'group_leader']);

// 从共享 schema 构建标签映射
const STAGE_LABELS: Record<string, string> = Object.fromEntries(
  stages['x-stages'].ordered_stages.map(s => [s.code, s.label])
);

interface Props {
  projects: Project[];
  workspaces: Workspace[];
  activeProject: Project | null;
  userRole: string;
  onSelect: (project: Project) => void;
  onAdd: (workspaceId: string, name: string) => Promise<unknown>;
  onAddWorkspace: (name: string) => Promise<unknown>;
  onDeleteProject: (projectId: string) => Promise<void>;
  onDeleteWorkspace: (workspaceId: string) => Promise<void>;
  onManageMembers?: (workspace: Workspace) => void;
}

export default function ProjectSelector({
  projects, workspaces, activeProject, userRole,
  onSelect, onAdd, onAddWorkspace, onDeleteProject, onDeleteWorkspace, onManageMembers,
}: Props) {
  const [open, setOpen] = useState(false);
  const [expandedWs, setExpandedWs] = useState<Set<string>>(new Set());
  const [addingInWs, setAddingInWs] = useState<string | null>(null);
  const [addingWs, setAddingWs] = useState(false);
  const [newName, setNewName] = useState('');
  const confirm = useConfirm();

  // 用已有的 useClickOutside hook 关闭下拉
  const containerRef = useClickOutside<HTMLDivElement>(() => setOpen(false), open);

  const canManage = CAN_MANAGE_ROLES.has(userRole);

  const projectsByWs = useMemo(() => {
    const map = new Map<string, Project[]>();
    for (const p of projects) {
      const list = map.get(p.workspace_id) ?? [];
      list.push(p);
      map.set(p.workspace_id, list);
    }
    return map;
  }, [projects]);

  const activeWsName = activeProject
    ? workspaces.find(w => w.id === activeProject.workspace_id)?.name
    : undefined;

  const handleOpen = useCallback(() => {
    if (!open && activeProject) {
      setExpandedWs(prev => new Set(prev).add(activeProject.workspace_id));
    }
    setOpen(!open);
  }, [open, activeProject]);

  const toggleWs = useCallback((wsId: string) => {
    setExpandedWs(prev => {
      const next = new Set(prev);
      if (next.has(wsId)) next.delete(wsId);
      else next.add(wsId);
      return next;
    });
  }, []);

  const handleAddProject = async (wsId: string) => {
    if (!newName.trim()) return;
    await onAdd(wsId, newName.trim());
    setNewName('');
    setAddingInWs(null);
  };

  const handleAddWorkspace = async () => {
    if (!newName.trim()) return;
    await onAddWorkspace(newName.trim());
    setNewName('');
    setAddingWs(false);
  };

  const handleDeleteProject = async (p: Project, e: React.MouseEvent) => {
    e.stopPropagation();
    const ok = await confirm({
      title: '删除项目',
      description: `确定要删除「${p.name}」吗？项目下所有数据将被清除。`,
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (ok) await onDeleteProject(p.id);
  };

  const handleDeleteWorkspace = async (ws: Workspace, e: React.MouseEvent) => {
    e.stopPropagation();
    const ok = await confirm({
      title: '删除工作空间',
      description: `确定要删除「${ws.name}」吗？工作空间下所有项目将被清除。`,
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (ok) await onDeleteWorkspace(ws.id);
  };

  const startAddProject = (wsId: string) => {
    setAddingInWs(wsId);
    setAddingWs(false);
    setNewName('');
  };

  const startAddWorkspace = () => {
    setAddingWs(true);
    setAddingInWs(null);
    setNewName('');
  };

  // ── 触发按钮 ──
  const triggerButton = workspaces.length === 0 && !activeProject ? (
    <Button variant="ghost" size="sm" onClick={handleOpen} className="text-xs text-amber-400">
      <Building2 className="h-4 w-4 mr-1" />
      {canManage ? '创建工作空间开始' : '暂无工作空间'}
    </Button>
  ) : (
    <Button variant="ghost" size="sm" onClick={handleOpen} className="flex items-center gap-1.5 max-w-[200px]">
      <FolderOpen className="h-4 w-4 shrink-0" />
      <span className="truncate text-xs">{activeProject ? activeProject.name : '选择项目'}</span>
      {activeProject?.stage && (
        <span className="text-[10px] text-muted-foreground shrink-0">
          {STAGE_LABELS[activeProject.stage] ?? activeProject.stage}
        </span>
      )}
      <ChevronDown className="h-3 w-3 shrink-0" />
    </Button>
  );

  return (
    <div className="relative" ref={containerRef}>
      {triggerButton}

      {open && (
        <div className="absolute top-full left-0 z-50 mt-1 w-80 rounded-md border bg-popover shadow-md">
          {/* 当前工作空间提示 */}
          {activeWsName && (
            <div className="px-3 py-1.5 border-b text-[10px] text-muted-foreground flex items-center gap-1">
              <Building2 className="h-3 w-3" /> {activeWsName}
            </div>
          )}

          <div className="max-h-72 overflow-y-auto p-1">
            {/* 空状态：无权限 */}
            {workspaces.length === 0 && !canManage && !addingWs && (
              <div className="px-3 py-6 text-sm text-muted-foreground text-center">
                <Building2 className="h-8 w-8 mx-auto mb-2 opacity-30" />
                <p>暂无可用工作空间</p>
                <p className="text-xs mt-1">请联系组长将你加入工作空间</p>
              </div>
            )}

            {/* 空状态：有权限，显示创建入口 */}
            {workspaces.length === 0 && canManage && !addingWs && (
              <div className="px-3 py-4 text-center">
                <Building2 className="h-8 w-8 mx-auto mb-2 opacity-30 text-muted-foreground" />
                <p className="text-sm text-muted-foreground mb-3">创建第一个工作空间</p>
                <Button size="sm" onClick={startAddWorkspace}>
                  <Plus className="h-3 w-3 mr-1" /> 创建工作空间
                </Button>
              </div>
            )}

            {/* 创建工作空间输入框（空状态和有数据状态共用） */}
            {addingWs && (
              <div className="flex gap-1 p-2">
                <input
                  className="flex-1 rounded border px-2 py-1.5 text-xs bg-background min-w-0"
                  placeholder="工作空间名称"
                  value={newName}
                  onChange={e => setNewName(e.target.value)}
                  onKeyDown={e => {
                    if (e.key === 'Enter') handleAddWorkspace();
                    if (e.key === 'Escape') { setAddingWs(false); setNewName(''); }
                  }}
                  autoFocus
                />
                <Button size="sm" className="h-8 text-xs px-3" onClick={handleAddWorkspace}>创建</Button>
              </div>
            )}

            {/* 工作空间列表 */}
            {workspaces.map(ws => {
              const isExpanded = expandedWs.has(ws.id);
              const wsProjects = projectsByWs.get(ws.id) ?? [];

              return (
                <div key={ws.id}>
                  <div className="flex items-center group">
                    <button
                      onClick={() => toggleWs(ws.id)}
                      className="flex-1 text-left px-3 py-2 rounded-sm text-sm hover:bg-accent flex items-center gap-2 font-medium text-muted-foreground"
                    >
                      {isExpanded ? <ChevronDown className="h-3 w-3 shrink-0" /> : <ChevronRight className="h-3 w-3 shrink-0" />}
                      <Building2 className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">{ws.name}</span>
                      <span className="text-[10px] text-muted-foreground ml-auto">{wsProjects.length}</span>
                    </button>
                    {canManage && (
                      <div className="flex opacity-0 group-hover:opacity-100 transition-opacity shrink-0 mr-1">
                        {onManageMembers && (
                          <button
                            onClick={(e) => { e.stopPropagation(); onManageMembers(ws); }}
                            className="p-1 rounded text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10"
                            title="管理成员"
                          >
                            <Users className="w-3 h-3" />
                          </button>
                        )}
                        <button
                          onClick={(e) => handleDeleteWorkspace(ws, e)}
                          className="p-1 rounded text-zinc-500 hover:text-red-400 hover:bg-red-500/10"
                          title="删除工作空间"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    )}
                  </div>

                  {isExpanded && (
                    <div className="ml-4 border-l border-border pl-2 my-0.5">
                      {wsProjects.map(p => (
                        <div key={p.id} className="flex items-center group/item">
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
                              onClick={(e) => handleDeleteProject(p, e)}
                              className="p-1 rounded text-zinc-500 hover:text-red-400 hover:bg-red-500/10 opacity-0 group-hover/item:opacity-100 transition-opacity shrink-0"
                              title="删除项目"
                            >
                              <Trash2 className="w-3 h-3" />
                            </button>
                          )}
                        </div>
                      ))}

                      {canManage && (
                        addingInWs === ws.id ? (
                          <div className="flex gap-1 py-1">
                            <input
                              className="flex-1 rounded border px-2 py-1 text-xs bg-background min-w-0"
                              placeholder="项目名称"
                              value={newName}
                              onChange={e => setNewName(e.target.value)}
                              onKeyDown={e => {
                                if (e.key === 'Enter') handleAddProject(ws.id);
                                if (e.key === 'Escape') { setAddingInWs(null); setNewName(''); }
                              }}
                              autoFocus
                            />
                            <Button size="sm" className="h-7 text-xs px-2" onClick={() => handleAddProject(ws.id)}>创建</Button>
                          </div>
                        ) : (
                          <button
                            onClick={() => startAddProject(ws.id)}
                            className="w-full text-left px-2 py-1.5 rounded-sm text-xs hover:bg-accent flex items-center gap-1 text-muted-foreground"
                          >
                            <Plus className="h-3 w-3" /> 新建项目
                          </button>
                        )
                      )}

                      {wsProjects.length === 0 && !canManage && (
                        <div className="px-2 py-1.5 text-xs text-muted-foreground">暂无项目</div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}

            {/* 底部：新建工作空间入口（有工作空间时） */}
            {workspaces.length > 0 && canManage && !addingWs && (
              <div className="border-t border-border mt-1 pt-1">
                <button
                  onClick={startAddWorkspace}
                  className="w-full text-left px-2 py-1.5 rounded-sm text-xs hover:bg-accent flex items-center gap-1 text-muted-foreground"
                >
                  <Plus className="h-3 w-3" /> 新建工作空间
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
