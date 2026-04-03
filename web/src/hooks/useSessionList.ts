/**
 * useSessionList — 会话列表管理 hook
 *
 * 从 LeftPane 的 ContextTab 提取，管理：
 * - 会话列表加载（按项目）
 * - 新建会话后自动刷新
 * - 会话重命名
 * - 会话删除（含确认弹窗）
 * - 会话切换
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  listProjectSessions,
  deleteSession,
  renameSession,
  type SessionInfo,
  type SessionUsage,
} from '../lib/api';
import { useConfirm } from '../components/ConfirmDialog';

interface UseSessionListOptions {
  projectId: string;
  userId: string;
  currentSessionId: string | null;
  onSwitchSession: (id: string, usage?: SessionUsage | null) => void;
  onNewSession: () => void;
}

export function useSessionList({
  projectId,
  userId,
  currentSessionId,
  onSwitchSession,
  onNewSession,
}: UseSessionListOptions) {
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState('');
  const confirm = useConfirm();

  // ── 加载会话列表 ──
  const loadSessions = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const data = await listProjectSessions(projectId, userId);
      setSessions(data);
    } catch {
      // 静默处理
    } finally {
      setLoading(false);
    }
  }, [projectId, userId]);

  // 项目切换时重新加载
  useEffect(() => { loadSessions(); }, [loadSessions]);

  // 当 currentSessionId 变化且不在列表中时（新建会话后），刷新一次列表
  const refreshedForSession = useRef<string | null>(null);
  useEffect(() => {
    if (
      currentSessionId &&
      currentSessionId !== refreshedForSession.current &&
      sessions.length > 0 &&
      !sessions.some(s => s.session_id === currentSessionId)
    ) {
      refreshedForSession.current = currentSessionId;
      loadSessions();
    }
  }, [currentSessionId, loadSessions]);

  // ── 切换 ──
  const handleChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    const value = e.target.value;
    if (value === '__new__') {
      onNewSession();
    } else if (value) {
      const target = sessions.find(s => s.session_id === value);
      onSwitchSession(value, target?.usage);
    }
  }, [sessions, onSwitchSession, onNewSession]);

  // ── 删除 ──
  const handleDelete = useCallback(async () => {
    if (!currentSessionId) return;
    const currentTitle = sessions.find(s => s.session_id === currentSessionId)?.title || '当前会话';
    const ok = await confirm({
      title: '删除会话',
      description: `确定要删除「${currentTitle}」吗？对话记录将永久丢失。`,
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (!ok) return;
    try {
      await deleteSession(currentSessionId, userId);
      const remaining = sessions.filter(s => s.session_id !== currentSessionId);
      if (remaining.length > 0) {
        await onSwitchSession(remaining[0].session_id, remaining[0].usage);
      } else {
        onNewSession();
      }
      await loadSessions();
    } catch {
      // 静默处理
    }
  }, [currentSessionId, sessions, confirm, onSwitchSession, onNewSession, loadSessions]);

  // ── 重命名 ──
  const startRename = useCallback((session: SessionInfo) => {
    setRenamingId(session.session_id);
    setRenameValue(session.title);
  }, []);

  const confirmRename = useCallback(async () => {
    if (!renamingId || !renameValue.trim()) return;
    try {
      await renameSession(renamingId, renameValue.trim(), userId);
      setRenamingId(null);
      await loadSessions();
    } catch {
      // 静默处理
    }
  }, [renamingId, renameValue, loadSessions]);

  const cancelRename = useCallback(() => setRenamingId(null), []);

  return {
    sessions,
    loading,
    renamingId,
    renameValue,
    setRenameValue,
    loadSessions,
    handleChange,
    handleDelete,
    startRename,
    confirmRename,
    cancelRename,
  };
}
