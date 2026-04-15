import { memo, useState, useEffect, useCallback, useMemo } from 'react';
import { Users, Plus, Trash2, Loader2, UserPlus, PanelLeft } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { ScrollArea } from '../../components/ui/scroll-area';
import type { TokenUsage } from '../../hooks/useAgent';
import type { SessionUsage } from '../../lib/api';
import type { InjectedFile } from './Workspace';
import { FilesTab } from './FilesTab';
import { ContextTab } from './ContextTab';
import { getProjectMembers, addProjectMember, removeProjectMember, type ProjectMember, searchUsers, type CloudUser } from '../../lib/cloud-api';
import { useProjectContext } from '../../contexts/ProjectContext';
import { useAuthContext } from '../../contexts/AuthContext';
import ProjectSelector from '../../components/ProjectSelector';
import { useToast } from '../../hooks/useToast';
import { useConfirm } from '../../components/ConfirmDialog';

interface LeftPaneProps {
  onInjectFile: (file: InjectedFile) => void;
  injectedFiles: InjectedFile[];
  usage: TokenUsage | null;
  projectId: string;
  userId: string;
  currentSessionId: string | null;
  isRunning: boolean;
  onSwitchSession: (sessionId: string, usage?: SessionUsage | null) => Promise<void>;
  onNewSession: () => void;
  /** 收起左侧面板；折叠后展开入口由 MiddlePane 承接 */
  onToggleLeft?: () => void;
}

export const LeftPane = memo(function LeftPane({ onInjectFile, injectedFiles, usage, projectId, userId, currentSessionId, isRunning, onSwitchSession, onNewSession, onToggleLeft }: LeftPaneProps) {
  const { projects, activeProject, selectProject, addProject, removeProject } = useProjectContext();
  const { user } = useAuthContext();
  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden">
      <div className="px-3 border-b border-zinc-800 shrink-0 h-14 flex items-center justify-between gap-2">
        <div className="min-w-0 flex-1">
          <ProjectSelector
            projects={projects}
            activeProject={activeProject}
            userRole={user?.role ?? 'user'}
            onSelect={selectProject}
            onAdd={addProject}
            onDeleteProject={removeProject}
          />
        </div>
        {onToggleLeft && (
          <button
            onClick={onToggleLeft}
            className="shrink-0 p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
            title="收起左侧面板"
          >
            <PanelLeft className="w-4 h-4" />
          </button>
        )}
      </div>

      <Tabs defaultValue="context" className="flex-1 flex flex-col overflow-hidden">
        <div className="px-4 pt-4 shrink-0">
          <TabsList className="w-full grid grid-cols-3 bg-zinc-900 border border-zinc-800">
            <TabsTrigger value="context" className="text-xs text-zinc-400 hover:text-white transition-colors">上下文</TabsTrigger>
            <TabsTrigger value="files" className="text-xs text-zinc-400 hover:text-white transition-colors">文件</TabsTrigger>
            <TabsTrigger value="members" className="text-xs text-zinc-400 hover:text-white transition-colors">成员</TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="context" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <ContextTab
            injectedFiles={injectedFiles}
            usage={usage}
            projectId={projectId}
            userId={userId}
            currentSessionId={currentSessionId}
            isRunning={isRunning}
            onSwitchSession={onSwitchSession}
            onNewSession={onNewSession}
          />
        </TabsContent>

        <TabsContent value="files" className="flex-1 overflow-hidden flex flex-col mt-0 px-4 py-3">
          <FilesTab onInjectFile={onInjectFile} />
        </TabsContent>

        <TabsContent value="members" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <MembersPanel projectId={projectId} userId={userId} />
        </TabsContent>
      </Tabs>
    </div>
  );
});

// ── 成员管理面板 ──

function MembersPanel({ projectId, userId }: { projectId: string; userId: string }) {
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [loading, setLoading] = useState(false);
  const [adding, setAdding] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<CloudUser[]>([]);
  const [searching, setSearching] = useState(false);
  const toast = useToast();
  const confirm = useConfirm();

  const loadMembers = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const data = await getProjectMembers(projectId);
      setMembers(data);
    } catch { /* silent */ }
    finally { setLoading(false); }
  }, [projectId]);

  useEffect(() => { loadMembers(); }, [loadMembers]);

  const memberIds = useMemo(() => new Set(members.map(m => m.user_id)), [members]);
  const isOwner = useMemo(() => members.some(m => m.user_id === userId && m.role === 'owner'), [members, userId]);

  const handleSearch = useCallback(async (q: string) => {
    setSearchQuery(q);
    if (q.length < 1) { setSearchResults([]); return; }
    setSearching(true);
    try {
      const users = await searchUsers(q);
      setSearchResults(users.filter(u => !memberIds.has(u.id)));
    } catch { /* silent */ }
    finally { setSearching(false); }
  }, [memberIds]);

  const handleAdd = async (userId: string) => {
    try {
      await addProjectMember(projectId, userId);
      toast.show('已添加成员');
      setSearchQuery('');
      setSearchResults([]);
      setAdding(false);
      await loadMembers();
    } catch {
      toast.show('添加失败');
    }
  };

  const handleRemove = async (userId: string, name: string) => {
    const ok = await confirm({
      title: '移除成员',
      description: `确定要将「${name}」从项目中移除吗？`,
      confirmLabel: '移除',
      variant: 'destructive',
    });
    if (!ok) return;
    try {
      await removeProjectMember(projectId, userId);
      toast.show('已移除成员');
      await loadMembers();
    } catch {
      toast.show('移除失败');
    }
  };

  if (!projectId) {
    return (
      <div className="flex-1 flex items-center justify-center text-sm text-zinc-500">
        请先选择一个项目
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      <div className="flex items-center justify-between mb-3 shrink-0">
        <span className="text-sm text-zinc-400">{members.length} 位成员</span>
        {isOwner && (
          <Button variant="ghost" size="sm" className="h-7 text-xs text-zinc-400 hover:text-indigo-400" onClick={() => setAdding(!adding)}>
            <UserPlus className="w-3.5 h-3.5 mr-1" /> 添加
          </Button>
        )}
      </div>

      {adding && (
        <div className="mb-3 space-y-2 shrink-0">
          <Input
            placeholder="搜索用户名..."
            value={searchQuery}
            onChange={(e) => handleSearch(e.target.value)}
            className="bg-zinc-900 border-zinc-800 text-sm h-8 ring-inset"
            autoFocus
          />
          {searching && <div className="text-xs text-zinc-500"><Loader2 className="w-3 h-3 inline animate-spin mr-1" />搜索中...</div>}
          {searchResults.length > 0 && (
            <div className="space-y-1 max-h-32 overflow-y-auto">
              {searchResults.map(u => (
                <button
                  key={u.id}
                  onClick={() => handleAdd(u.id)}
                  className="w-full flex items-center justify-between px-2 py-1.5 rounded text-sm hover:bg-zinc-800 transition-colors"
                >
                  <div className="flex flex-col items-start min-w-0">
                    <span className="text-zinc-300 truncate">{u.display_name || u.username}</span>
                    <span className="text-[10px] text-zinc-500">工号 {u.username}</span>
                  </div>
                  <Plus className="w-3.5 h-3.5 text-indigo-400 shrink-0 ml-2" />
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {toast.message && (
        <div className="mb-2 px-3 py-1.5 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400 shrink-0">
          {toast.message}
        </div>
      )}

      <ScrollArea className="flex-1">
        {loading ? (
          <div className="text-center py-4 text-zinc-500 text-sm"><Loader2 className="w-4 h-4 inline animate-spin mr-1" />加载中...</div>
        ) : (
          <div className="space-y-1">
            {members.map(m => (
              <div key={m.user_id} className="flex items-center justify-between px-2 py-2 rounded-md hover:bg-zinc-800/50 group">
                <div className="flex items-center gap-2 min-w-0">
                  <div className="w-7 h-7 rounded-full bg-zinc-800 flex items-center justify-center shrink-0">
                    <Users className="w-3.5 h-3.5 text-zinc-400" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm text-zinc-300 truncate">{m.display_name || m.username}</div>
                    <div className="text-[10px] text-zinc-600 truncate">
                      工号 {m.username} · {m.role === 'owner' ? '组长' : '成员'}
                    </div>
                  </div>
                </div>
                {isOwner && m.role !== 'owner' && (
                  <button
                    onClick={() => handleRemove(m.user_id, m.display_name || m.username)}
                    className="p-1 rounded text-zinc-600 hover:text-red-400 hover:bg-red-500/10 opacity-0 group-hover:opacity-100 transition-opacity shrink-0"
                    title="移除成员"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </ScrollArea>
    </div>
  );
}
