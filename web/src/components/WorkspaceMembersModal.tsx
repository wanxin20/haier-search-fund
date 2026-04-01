/**
 * 工作空间成员管理弹窗 — 组长可按用户名搜索并添加/移除成员。
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { Users, Search, Loader2, UserPlus, X, Crown } from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from './ui/dialog';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { ScrollArea } from './ui/scroll-area';
import {
  type Workspace,
  type WorkspaceMember,
  getWorkspaceMembers,
  addWorkspaceMember,
  removeWorkspaceMember,
  searchUsers,
  type CloudUser,
} from '../lib/cloud-api';

interface Props {
  workspace: Workspace | null;
  onClose: () => void;
}

export function WorkspaceMembersModal({ workspace, onClose }: Props) {
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 搜索添加
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<CloudUser[]>([]);
  const [searching, setSearching] = useState(false);
  const [adding, setAdding] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const searchTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
  // 用 ref 保存最新 members，避免 setTimeout 闭包捕获旧值
  const membersRef = useRef(members);
  membersRef.current = members;

  // 加载成员列表
  const loadMembers = useCallback(async () => {
    if (!workspace) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getWorkspaceMembers(workspace.id);
      setMembers(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载成员失败');
    } finally {
      setLoading(false);
    }
  }, [workspace]);

  useEffect(() => {
    if (workspace) {
      loadMembers();
      setQuery('');
      setResults([]);
    }
    // 清理：关闭弹窗时取消挂起的搜索定时器
    return () => clearTimeout(searchTimer.current);
  }, [workspace, loadMembers]);

  // 搜索用户（防抖 300ms）
  const handleSearch = useCallback((value: string) => {
    setQuery(value);
    clearTimeout(searchTimer.current);
    if (!value.trim()) {
      setResults([]);
      return;
    }
    searchTimer.current = setTimeout(async () => {
      setSearching(true);
      try {
        const users = await searchUsers(value.trim());
        // 通过 ref 读取最新 members，避免闭包捕获旧值
        const memberIds = new Set(membersRef.current.map(m => m.user_id));
        setResults(users.filter(u => !memberIds.has(u.id)));
      } catch {
        // 搜索失败静默处理
      } finally {
        setSearching(false);
      }
    }, 300);
  }, []);

  // 添加成员
  const handleAdd = useCallback(async (user: CloudUser) => {
    if (!workspace) return;
    setAdding(user.id);
    try {
      const added = await addWorkspaceMember(workspace.id, user.id);
      // 本地追加新成员，避免重新请求整个列表
      setMembers(prev => [...prev, added]);
      setResults(prev => prev.filter(u => u.id !== user.id));
      setQuery('');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '添加失败');
    } finally {
      setAdding(null);
    }
  }, [workspace]);

  // 移除成员
  const handleRemove = useCallback(async (userId: string) => {
    if (!workspace) return;
    setRemoving(userId);
    try {
      await removeWorkspaceMember(workspace.id, userId);
      setMembers(prev => prev.filter(m => m.user_id !== userId));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '移除失败');
    } finally {
      setRemoving(null);
    }
  }, [workspace]);

  const isOpen = workspace !== null;

  return (
    <Dialog open={isOpen} onOpenChange={(open) => { if (!open) onClose(); }}>
      <DialogContent
        className="sm:max-w-md"
        style={{
          background: '#fff',
          border: '1px solid rgba(77,108,248,0.12)',
          boxShadow: '0 20px 60px rgba(30,45,107,0.15)',
          borderRadius: '1rem',
        }}
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Users className="w-4 h-4 text-indigo-400" />
            成员管理
          </DialogTitle>
          {workspace && (
            <DialogDescription>{workspace.name}</DialogDescription>
          )}
        </DialogHeader>

        {/* 搜索添加区 */}
        <div className="space-y-2">
          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-zinc-500" />
            <input
              value={query}
              onChange={(e) => handleSearch(e.target.value)}
              placeholder="输入用户名搜索并添加..."
              className="w-full pl-8 pr-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-sm text-zinc-200 placeholder:text-zinc-500 focus:outline-none focus:border-indigo-500"
            />
            {searching && <Loader2 className="absolute right-2.5 top-2.5 h-3.5 w-3.5 text-zinc-500 animate-spin" />}
          </div>

          {/* 搜索结果 */}
          {results.length > 0 && (
            <div className="border border-zinc-700 rounded-lg overflow-hidden">
              {results.slice(0, 5).map(user => (
                <div key={user.id} className="flex items-center justify-between px-3 py-2 hover:bg-zinc-800/50 text-sm">
                  <div className="min-w-0">
                    <span className="text-zinc-200">{user.username}</span>
                    {user.display_name && (
                      <span className="text-zinc-500 ml-1.5 text-xs">({user.display_name})</span>
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-7 px-2 text-indigo-400 hover:text-indigo-300 hover:bg-indigo-500/10 shrink-0"
                    disabled={adding === user.id}
                    onClick={() => handleAdd(user)}
                  >
                    {adding === user.id ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <><UserPlus className="w-3.5 h-3.5 mr-1" />添加</>
                    )}
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 错误提示 */}
        {error && (
          <div className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-md px-3 py-1.5">
            {error}
          </div>
        )}

        {/* 成员列表 */}
        <div className="space-y-1.5">
          <div className="text-xs text-zinc-500 uppercase tracking-wider">
            当前成员 ({members.length})
          </div>
          <ScrollArea className="max-h-48">
            {loading ? (
              <div className="flex items-center justify-center py-6 text-zinc-500 text-sm">
                <Loader2 className="w-4 h-4 animate-spin mr-2" /> 加载中...
              </div>
            ) : members.length === 0 ? (
              <div className="text-center py-6 text-zinc-500 text-sm">暂无成员</div>
            ) : (
              <div className="space-y-1">
                {members.map(m => (
                  <div key={m.user_id} className="flex items-center justify-between px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-sm">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="text-zinc-200 truncate">{m.username}</span>
                      {m.display_name && (
                        <span className="text-zinc-500 text-xs truncate">({m.display_name})</span>
                      )}
                      {m.role === 'owner' && (
                        <Badge variant="secondary" className="text-[10px] bg-amber-500/10 text-amber-400 border-amber-500/20 shrink-0">
                          <Crown className="w-2.5 h-2.5 mr-0.5" />所有者
                        </Badge>
                      )}
                    </div>
                    {m.role !== 'owner' && (
                      <button
                        onClick={() => handleRemove(m.user_id)}
                        disabled={removing === m.user_id}
                        className="p-1 rounded text-zinc-500 hover:text-red-400 hover:bg-red-500/10 transition-colors disabled:opacity-40 shrink-0"
                        title="移除成员"
                      >
                        {removing === m.user_id ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        ) : (
                          <X className="w-3.5 h-3.5" />
                        )}
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </ScrollArea>
        </div>
      </DialogContent>
    </Dialog>
  );
}
