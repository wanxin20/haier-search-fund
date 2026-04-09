import { useMemo } from 'react';
import { FileText, Loader2, Plus, Paperclip, Pencil, Trash2, Activity, MessageSquare, Check, X } from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { useSessionList } from '../../hooks/useSessionList';
import type { TokenUsage } from '../../hooks/useAgent';
import { formatSize } from '../../lib/utils';
import type { SessionUsage } from '../../lib/api';
import type { InjectedFile } from './Workspace';

const TZ = 'Asia/Shanghai';

function formatTokens(n: number): string {
  if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return String(n);
}

function formatModelName(model: string): string {
  const newFmt = model.match(/^claude-([a-z]+)-(\d+(?:[.-]\d+)?)/);
  if (newFmt) {
    const family = newFmt[1].charAt(0).toUpperCase() + newFmt[1].slice(1);
    const version = newFmt[2].replace('-', '.');
    return `Claude ${family} ${version}`;
  }
  const oldFmt = model.match(/^claude-(\d+)-(\d+)-([a-z]+)/);
  if (oldFmt) {
    const family = oldFmt[3].charAt(0).toUpperCase() + oldFmt[3].slice(1);
    return `Claude ${family} ${oldFmt[1]}.${oldFmt[2]}`;
  }
  return model;
}

interface ContextTabProps {
  injectedFiles: InjectedFile[];
  usage: TokenUsage | null;
  projectId: string;
  userId: string;
  currentSessionId: string | null;
  isRunning: boolean;
  onSwitchSession: (sessionId: string, usage?: SessionUsage | null) => Promise<void>;
  onNewSession: () => void;
}

export function ContextTab({ injectedFiles, usage, projectId, userId, currentSessionId, isRunning, onSwitchSession, onNewSession }: ContextTabProps) {
  const {
    sessions, loading: sessionsLoading,
    renamingId, renameValue, setRenameValue,
    handleDelete: handleDeleteSession,
    startRename: handleStartRename,
    confirmRename: handleConfirmRename,
    cancelRename,
  } = useSessionList({ projectId, userId, currentSessionId, isRunning, onSwitchSession, onNewSession });

  const MAX_CONTEXT = 200_000;
  const { contextTokens, contextPct } = useMemo(() => {
    const ctx = usage?.inputTokens ?? 0;
    return { contextTokens: ctx, contextPct: Math.min(100, Math.round((ctx / MAX_CONTEXT) * 100)) };
  }, [usage]);

  const formatSessionDate = (dateStr: string) => {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    const now = new Date();
    const diff = now.getTime() - d.getTime();
    if (diff < 86400000) return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', timeZone: TZ });
    if (diff < 604800000) return d.toLocaleDateString('zh-CN', { weekday: 'short', hour: '2-digit', minute: '2-digit', timeZone: TZ });
    return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', timeZone: TZ });
  };

  return (
    <ScrollArea className="flex-1">
      <div className="space-y-5">

        {/* ── Section 1: 会话切换 ── */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
              <MessageSquare className="w-4 h-4" /> 会话
            </h3>
            <div className="flex gap-1">
              <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-indigo-400" onClick={onNewSession} title="新建会话">
                <Plus className="w-3 h-3" />
              </Button>
              {currentSessionId && (
                <>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 text-zinc-400 hover:text-indigo-400"
                    onClick={() => {
                      const s = sessions.find(s => s.session_id === currentSessionId);
                      if (s) handleStartRename(s);
                    }}
                    title="重命名会话"
                  >
                    <Pencil className="w-3 h-3" />
                  </Button>
                  <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-red-400" onClick={handleDeleteSession} title="删除当前会话">
                    <Trash2 className="w-3 h-3" />
                  </Button>
                </>
              )}
            </div>
          </div>

          <div className="bg-zinc-900 rounded-lg border border-zinc-800 overflow-hidden">
            {renamingId ? (
              <div className="flex items-center gap-1 p-2">
                <Input
                  value={renameValue}
                  onChange={(e) => setRenameValue((e.target as HTMLInputElement).value)}
                  className="bg-zinc-800 border-zinc-700 text-sm h-7 flex-1"
                  autoFocus
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleConfirmRename();
                    if (e.key === 'Escape') cancelRename();
                  }}
                />
                <button onClick={handleConfirmRename} className="p-1 text-emerald-400 hover:text-emerald-300" title="确认">
                  <Check className="w-3.5 h-3.5" />
                </button>
                <button onClick={() => cancelRename()} className="p-1 text-zinc-500 hover:text-zinc-300" title="取消">
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            ) : (
              <div className="max-h-[7.5rem] overflow-y-auto">
                {!currentSessionId && (
                  <div className="px-3 py-2 text-sm text-zinc-200 bg-indigo-500/10 border-l-2 border-indigo-500">
                    新会话
                  </div>
                )}
                {sessions.map(s => {
                  const isActive = s.session_id === currentSessionId;
                  const displayTitle = s.title || '未命名会话';
                  const timeStr = formatSessionDate(s.updated_at || s.created_at);
                  const fullTitle = `${displayTitle} — ${timeStr}`;
                  return (
                    <div
                      key={s.session_id}
                      onClick={() => onSwitchSession(s.session_id, s.usage)}
                      title={fullTitle}
                      className={`flex items-center px-3 py-2 text-sm cursor-pointer transition-colors ${
                        isActive
                          ? 'bg-indigo-500/10 border-l-2 border-indigo-500 text-zinc-200'
                          : 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-200 border-l-2 border-transparent'
                      }`}
                    >
                      <span className="truncate flex-1 min-w-0">{displayTitle}</span>
                      <span className="text-zinc-600 text-xs ml-2 shrink-0">{timeStr}</span>
                    </div>
                  );
                })}
                <div
                  onClick={onNewSession}
                  className="px-3 py-2 text-sm cursor-pointer text-zinc-500 hover:text-indigo-400 hover:bg-zinc-800 transition-colors border-l-2 border-transparent"
                >
                  + 新建会话
                </div>
              </div>
            )}
          </div>

          {sessionsLoading && (
            <div className="flex items-center gap-2 text-zinc-500 text-xs">
              <Loader2 className="w-3 h-3 animate-spin" /> 加载会话列表...
            </div>
          )}

          {!sessionsLoading && sessions.length > 0 && (
            <div className="text-xs text-zinc-500">
              共 {sessions.length} 个会话
            </div>
          )}
        </div>

        {/* ── Section 2: 当前上下文 ── */}
        <div className="space-y-2">
          <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
            <Paperclip className="w-4 h-4" /> 当前上下文
          </h3>
          <div className="bg-zinc-900 rounded-lg p-3 border border-zinc-800 text-sm text-zinc-300">
            {injectedFiles.length === 0 ? (
              <p className="text-zinc-500 text-xs">暂无注入文件</p>
            ) : (
              <div className="space-y-1.5">
                {injectedFiles.map(f => (
                  <div key={f.id} className="flex items-center gap-2">
                    <FileText className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                    <span className="text-xs truncate flex-1">{f.name}</span>
                    {f.size != null && <span className="text-[10px] text-zinc-600 shrink-0">{formatSize(f.size)}</span>}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* ── Section 3: 资源使用情况 ── */}
        <div className="space-y-2">
          <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
            <Activity className="w-4 h-4" /> 资源使用情况
          </h3>
          <div className="bg-zinc-900 rounded-lg p-3 border border-zinc-800 text-sm text-zinc-300 space-y-3">
            {usage?.model && (
              <div className="flex items-center justify-between text-xs">
                <span className="text-zinc-500">模型</span>
                <span className="text-indigo-400 font-mono">{formatModelName(usage.model)}</span>
              </div>
            )}
            <div>
              <div className="flex justify-between mb-1 text-xs">
                <span>上下文占用</span>
                <span className="text-indigo-400">{usage ? `${formatTokens(contextTokens)} / 200K` : '—'}</span>
              </div>
              <div className="h-1.5 bg-zinc-800 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${contextPct > 80 ? 'bg-amber-500' : ''}`}
                  style={{ width: `${contextPct}%`, ...(contextPct <= 80 ? { background: 'linear-gradient(90deg, #4d6cf8, #7b93ff)' } : {}) }}
                />
              </div>
            </div>
            {usage && (
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-500">
                <span>输入: {formatTokens(usage.inputTokens)}</span>
                <span>输出: {formatTokens(usage.outputTokens)}</span>
              </div>
            )}
            <div className="flex items-center gap-2 text-xs">
              <div className={`w-2 h-2 rounded-full ${injectedFiles.length > 0 ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-600'}`} />
              <span>已注入 {injectedFiles.length} 个文件</span>
            </div>
          </div>
        </div>

      </div>
    </ScrollArea>
  );
}
