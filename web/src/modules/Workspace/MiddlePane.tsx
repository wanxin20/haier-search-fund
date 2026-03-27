import React, { useState, useRef, useEffect, useCallback, memo } from 'react';
import { Send, Paperclip, Bot, User, Check, ChevronRight, ChevronDown, Loader2, FileText, Square, History, Plus, Trash2, PanelLeftClose, PanelRightClose, WifiOff } from 'lucide-react';
import { getSessions, deleteSession, type SessionInfo } from '../../lib/api';
import type { InjectedFile } from './Workspace';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { useAgent, type ChatMessage, type ToolCallEvent, type ToolResultEvent } from '../../hooks/useAgent';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';
import { MarkdownContent } from '../../components/MarkdownContent';
import { useClickOutside } from '../../hooks/useClickOutside';
import { useNetworkStatus } from '../../hooks/useNetworkStatus';
import { useConfirm } from '../../components/ConfirmDialog';

// ── Sub-components (pure presentation, unchanged UI) ──

function UserBubble({ content }: { content: string }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full bg-zinc-800 flex items-center justify-center shrink-0">
        <User className="w-4 h-4 text-zinc-400" />
      </div>
      <div className="flex-1 space-y-2">
        <div className="font-medium text-zinc-200">你</div>
        <div className="text-zinc-300 leading-relaxed whitespace-pre-wrap">{content}</div>
      </div>
    </div>
  );
}

function ToolTrace({ toolCalls, toolResults }: { toolCalls: ToolCallEvent[]; toolResults: ToolResultEvent[] }) {
  const [expanded, setExpanded] = useState(false);
  if (toolCalls.length === 0) return null;

  const resultMap = new Map(toolResults.map((r) => [r.call_id, r]));

  return (
    <div className="ml-12 border border-zinc-800 rounded-lg bg-zinc-900/50 overflow-hidden" aria-label="工具调用详情">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between p-3 hover:bg-zinc-800/50 transition-colors text-sm text-zinc-400"
      >
        <div className="flex items-center gap-2">
          {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          <span className="font-mono">智能体编排追踪 ({toolCalls.length} 步)</span>
        </div>
      </button>

      {expanded && (
        <div className="p-4 border-t border-zinc-800 space-y-3 font-mono text-xs text-zinc-400 bg-black/20">
          {toolCalls.map((tc) => {
            const result = resultMap.get(tc.call_id);
            const done = !!result;
            return (
              <div key={tc.call_id} className="flex items-start gap-3">
                {done ? (
                  <Check className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                ) : (
                  <Loader2 className="w-4 h-4 text-amber-500 animate-spin shrink-0 mt-0.5" />
                )}
                <div>
                  <span className={done ? 'text-emerald-400' : 'text-amber-400'}>[{tc.tool}]</span>
                  <div className="text-zinc-400 mt-1">
                    {done ? (
                      <>
                        {result!.output.slice(0, 200)}
                        {result!.output.length > 200 && <span className="text-zinc-600"> …({result!.output.length} 字符)</span>}
                      </>
                    ) : '执行中...'}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

const AssistantBubble = memo(function AssistantBubble({ msg, isStreaming }: { msg: ChatMessage; isStreaming: boolean }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center shrink-0">
        <Bot className="w-4 h-4 text-indigo-400" />
      </div>
      <div className="flex-1 space-y-4">
        <div className="font-medium text-indigo-300">Agent</div>

        {/* Thinking (collapsed by default) */}
        {msg.thinking && (
          <details className="text-xs text-zinc-500 bg-zinc-900/50 rounded p-2 border border-zinc-800">
            <summary className="cursor-pointer text-zinc-400">思考过程...</summary>
            <div className="mt-2 whitespace-pre-wrap">{msg.thinking}</div>
          </details>
        )}

        {/* Tool trace */}
        {(msg.toolCalls?.length ?? 0) > 0 && (
          <ToolTrace toolCalls={msg.toolCalls!} toolResults={msg.toolResults ?? []} />
        )}

        {/* Main text */}
        {msg.content && (
          <div className="text-zinc-300 leading-relaxed">
            <MarkdownContent content={msg.content} />
            {isStreaming && <span className="inline-block w-2 h-4 bg-indigo-400 ml-1 animate-pulse" />}
          </div>
        )}

        {/* Artifacts */}
        {msg.artifacts?.map((a, i) => (
          <div key={i}>
            <ArtifactRenderer artifact={a} />
          </div>
        ))}
      </div>
    </div>
  );
});

// ── Main Component ──

interface MiddlePaneProps {
  agent: ReturnType<typeof useAgent>;
  injectedFiles: InjectedFile[];
  onRemoveFile: (path: string) => void;
  onToggleLeft?: () => void;
  onToggleRight?: () => void;
  leftOpen?: boolean;
  rightOpen?: boolean;
}

export function MiddlePane({ agent, injectedFiles, onRemoveFile, onToggleLeft, onToggleRight, leftOpen, rightOpen }: MiddlePaneProps) {
  const { messages, isRunning, error, send, stop } = agent;
  const [input, setInput] = useState('');
  const online = useNetworkStatus();
  const confirm = useConfirm();
  const scrollContainerRef = useRef<HTMLDivElement>(null);

  const [showSessions, setShowSessions] = useState(false);
  const sessionsDropdownRef = useClickOutside<HTMLDivElement>(() => setShowSessions(false), showSessions);
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [loadingSessions, setLoadingSessions] = useState(false);

  const sessionsLoaded = useRef(false);
  const loadSessions = async (force = false) => {
    if (!force && sessionsLoaded.current) return;
    setLoadingSessions(true);
    try {
      const data = await getSessions();
      setSessions(data);
      sessionsLoaded.current = true;
    } catch {
      setSessions([]);
      sessionsLoaded.current = false;
    } finally {
      setLoadingSessions(false);
    }
  };

  const handleNewSession = () => {
    agent.clear();
    setShowSessions(false);
  };

  const handleSelectSession = (sessionId: string) => {
    agent.loadSession(sessionId);
    setShowSessions(false);
  };

  const handleDeleteSession = async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    const ok = await confirm({
      title: '删除会话',
      description: '确定要删除这个会话吗？此操作不可撤销。',
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (!ok) return;
    try {
      await deleteSession(sessionId);
      setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
    } catch {
      // deletion failed — keep session in list
    }
  };

  // Cache the scrollable viewport element (inside ScrollArea) to avoid repeated querySelector
  const viewportRef = useRef<HTMLElement | null>(null);
  const getViewport = () => {
    if (!viewportRef.current && scrollContainerRef.current) {
      viewportRef.current = scrollContainerRef.current.querySelector('[data-slot="scroll-area-viewport"]') as HTMLElement | null;
    }
    return viewportRef.current;
  };

  // Smart auto-scroll: only scroll if user is near the bottom
  const isNearBottomRef = useRef(true);

  const handleScroll = useCallback(() => {
    const el = getViewport();
    if (!el) return;
    const threshold = 150;
    isNearBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < threshold;
  }, []);

  // Attach scroll listener to the actual viewport element (Radix ScrollArea
  // doesn't forward onScroll from the outer wrapper to the internal viewport).
  useEffect(() => {
    const el = getViewport();
    if (!el) return;
    const handler = handleScroll;
    el.addEventListener('scroll', handler, { passive: true });
    return () => el.removeEventListener('scroll', handler);
  }, [handleScroll, messages.length]);

  const scrollRafRef = useRef(0);
  useEffect(() => {
    if (!isNearBottomRef.current) return;
    cancelAnimationFrame(scrollRafRef.current);
    scrollRafRef.current = requestAnimationFrame(() => {
      const el = getViewport();
      if (el) el.scrollTop = el.scrollHeight;
    });
    return () => cancelAnimationFrame(scrollRafRef.current);
  }, [messages]);

  const handleSend = () => {
    const text = input.trim();
    if (!text || isRunning) return;
    setInput('');

    let context: Record<string, unknown> | undefined;
    if (injectedFiles.length > 0) {
      const fileTexts = injectedFiles
        .map((f) => `=== ${f.name} ===\n${f.content}`)
        .join('\n\n');
      context = {
        extra_instructions: `以下是用户选中的参考文件内容，请结合这些内容回答问题：\n\n${fileTexts}`,
      };
    }

    send(text, context);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 relative">
      {/* Header */}
      <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-3 shrink-0 bg-zinc-900/80 backdrop-blur-sm relative">
        <div className="flex items-center gap-2">
          {onToggleLeft && leftOpen && (
            <button onClick={onToggleLeft} className="p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors" title="收起左侧面板">
              <PanelLeftClose className="w-4 h-4" />
            </button>
          )}
          <div className={`w-2 h-2 rounded-full ${isRunning ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-600'}`} />
          <span className="font-medium text-zinc-100">对话</span>
          <Badge variant="outline" className="text-zinc-400 border-zinc-700 bg-zinc-800/50">Claude Agent SDK</Badge>
          <div className="relative" ref={sessionsDropdownRef} onKeyDown={(e) => { if (e.key === 'Escape') setShowSessions(false); }}>
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 text-zinc-400 hover:text-zinc-100"
              onClick={() => { setShowSessions(!showSessions); if (!showSessions) loadSessions(); }}
              title="会话历史"
            >
              <History className="w-4 h-4" />
            </Button>
            {showSessions && (
              <div className="absolute top-full left-0 mt-1 w-72 bg-zinc-900 border border-zinc-700 rounded-lg shadow-xl z-50 py-1 max-h-80 overflow-auto overscroll-contain">
                <button
                  onClick={handleNewSession}
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-indigo-400 hover:bg-zinc-800"
                >
                  <Plus className="w-4 h-4" /> 新建会话
                </button>
                <div className="border-t border-zinc-800 my-1" />
                {loadingSessions && <div className="px-3 py-2 text-xs text-zinc-500">加载中...</div>}
                {!loadingSessions && sessions.length === 0 && (
                  <div className="px-3 py-2 text-xs text-zinc-500">暂无历史会话</div>
                )}
                {sessions.map((s) => (
                  <div
                    role="button"
                    tabIndex={0}
                    key={s.session_id}
                    onClick={() => handleSelectSession(s.session_id)}
                    onKeyDown={(e) => e.key === 'Enter' && handleSelectSession(s.session_id)}
                    className={`w-full flex items-center justify-between gap-2 px-3 py-2 text-sm hover:bg-zinc-800 group cursor-pointer ${
                      agent.sessionId === s.session_id ? 'text-indigo-400' : 'text-zinc-300'
                    }`}
                  >
                    <div className="min-w-0 text-left">
                      <div className="truncate">{s.title || '未命名会话'}</div>
                      <div className="text-[10px] text-zinc-500">{s.created_at?.slice(0, 16)}</div>
                    </div>
                    <button
                      onClick={(e) => handleDeleteSession(s.session_id, e)}
                      className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1 text-zinc-500 hover:text-red-400"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {agent.usage && (
            <span className="text-xs text-zinc-500 font-mono">
              {agent.usage.inputTokens.toLocaleString()} in / {agent.usage.outputTokens.toLocaleString()} out
            </span>
          )}
          {error && <span className="text-sm text-red-400">{error}</span>}
          {onToggleRight && rightOpen && (
            <button onClick={onToggleRight} className="p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors" title="收起右侧面板">
              <PanelRightClose className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      {/* Chat Area */}
      <ScrollArea className="flex-1" ref={scrollContainerRef}>
        <div className="max-w-3xl mx-auto space-y-8 pb-20 p-6" role="log" aria-label="对话消息" aria-live="polite">
          {!online && (
            <div className="px-4 py-2 bg-amber-500/10 border-b border-amber-500/20 text-amber-400 text-xs flex items-center gap-2">
              <WifiOff className="w-3.5 h-3.5 shrink-0" />
              网络连接断开 — 部分功能不可用
            </div>
          )}
          {messages.length === 0 && (
            <div className="text-center text-zinc-500 mt-20">
              <Bot className="w-12 h-12 mx-auto mb-4 text-zinc-700" />
              {agent.sessionId ? (
                <>
                  <p className="text-lg">继续历史会话</p>
                  <p className="text-sm mt-1 max-w-md mx-auto">已加载会话上下文。发送消息即可继续对话，Agent 会记住之前的内容。</p>
                </>
              ) : (
                <>
                  <p className="text-lg">Haier Search Fund AI 助手</p>
                  <p className="text-sm mt-1">发送消息开始对话</p>
                </>
              )}
            </div>
          )}

          {messages.map((msg, i) => (
            <div key={msg.id}>
              {msg.role === 'user' ? (
                <UserBubble content={msg.content} />
              ) : (
                <AssistantBubble
                  msg={msg}
                  isStreaming={isRunning && i === messages.length - 1}
                />
              )}
            </div>
          ))}
        </div>
      </ScrollArea>

      {/* Input Area */}
      <div className="p-4 bg-zinc-950 border-t border-zinc-800 shrink-0">
          {injectedFiles.length > 0 && (
            <div className="max-w-3xl mx-auto mb-2 flex flex-wrap gap-1.5">
              {injectedFiles.map((f) => (
                <span key={f.path} className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400 max-w-[200px]">
                  <Paperclip className="w-3 h-3 shrink-0" />
                  <span className="truncate" title={f.name}>{f.name}</span>
                  <button onClick={() => onRemoveFile(f.path)} className="ml-0.5 hover:text-red-400 shrink-0">&times;</button>
                </span>
              ))}
            </div>
          )}
        <div className="max-w-3xl mx-auto relative">
          <div className="relative rounded-xl border border-zinc-700 bg-zinc-900 focus-within:border-indigo-500 focus-within:ring-1 focus-within:ring-indigo-500 transition-all shadow-lg">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isRunning}
              placeholder={isRunning ? '等待回复中...' : '发送消息给 Agent...'}
              className="w-full bg-transparent border-0 focus:ring-0 resize-none p-4 text-zinc-100 placeholder:text-zinc-400 min-h-[80px] max-h-[200px] text-sm"
              rows={2}
              aria-label="输入消息"
            />
            <div className="flex items-center justify-end p-2 border-t border-zinc-800/50">
              {isRunning ? (
                <Button
                  size="icon"
                  onClick={stop}
                  className="h-8 w-8 bg-red-600 hover:bg-red-700 text-white rounded-full transition-colors"
                  aria-label="停止生成"
                >
                  <Square className="w-3 h-3" />
                </Button>
              ) : (
                <Button
                  size="icon"
                  onClick={handleSend}
                  disabled={!input.trim()}
                  className="h-8 w-8 bg-indigo-600 hover:bg-indigo-700 text-white rounded-full transition-colors disabled:opacity-50"
                  aria-label="发送消息"
                >
                  <Send className="w-4 h-4" />
                </Button>
              )}
            </div>
          </div>
          <div className="text-center mt-2">
            <span className="text-[10px] text-zinc-400 font-mono uppercase tracking-widest">Haier Search Fund Agent</span>
          </div>
        </div>
      </div>
    </div>
  );
}
