import React, { useState, useRef, useEffect, useCallback, useMemo, memo } from 'react';
import { Send, Paperclip, Bot, User, Square, PanelLeftClose, PanelRightClose, WifiOff, FolderOpen, Zap, FileText, Search, Loader2, Brain, ChevronRight, ChevronDown } from 'lucide-react';
import type { InjectedFile } from './Workspace';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Button } from '../../components/ui/button';
import { useAgent, type ChatMessage, type ToolCallEvent, type ToolResultEvent } from '../../hooks/useAgent';
import { usePopoverPicker } from '../../hooks/usePopoverPicker';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';
import { MarkdownContent } from '../../components/MarkdownContent';
import { useNetworkStatus } from '../../hooks/useNetworkStatus';
import { getFileTree, type VFSNode, getFileDownloadUrl } from '../../lib/cloud-api';
import { getSkills, type SkillInfo } from '../../lib/api';
import { ToolTrace } from '../../components/ToolTrace';
import ProjectSelector from '../../components/ProjectSelector';
import { WorkspaceMembersModal } from '../../components/WorkspaceMembersModal';
import { StagePipeline } from '../../components/StagePipeline';
import { useProjectContext } from '../../contexts/ProjectContext';
import { useAuthContext } from '../../contexts/AuthContext';
import type { Workspace } from '../../lib/cloud-api';

// ── Sub-components (pure presentation, unchanged UI) ──

function UserBubble({ content }: { content: string }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0" style={{ background: 'var(--th-bg-elevated, #edf1fc)' }}>
        <User className="w-4 h-4 text-zinc-400" />
      </div>
      <div className="flex-1 space-y-2">
        <div className="font-medium text-zinc-200">你</div>
        <div className="text-zinc-300 leading-relaxed whitespace-pre-wrap rounded-2xl px-4 py-3" style={{ background: 'rgba(77, 108, 248, 0.04)' }}>{content}</div>
      </div>
    </div>
  );
}

function ThinkingBlock({ content }: { content: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded-lg overflow-hidden border border-zinc-800/60">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center gap-3 px-3 py-2.5 hover:bg-zinc-800/30 transition-colors text-xs text-zinc-400"
      >
        {open ? <ChevronDown className="w-3.5 h-3.5 shrink-0" /> : <ChevronRight className="w-3.5 h-3.5 shrink-0" />}
        <Brain className="w-3.5 h-3.5 shrink-0 text-zinc-500" />
        <span className="text-zinc-300">思考过程</span>
      </button>
      {open && (
        <div className="px-3 pb-3 border-t border-zinc-800/50">
          <div className="mt-2 text-xs text-zinc-500 whitespace-pre-wrap leading-relaxed">{content}</div>
        </div>
      )}
    </div>
  );
}

const AssistantBubble = memo(function AssistantBubble({ msg, isStreaming }: { msg: ChatMessage; isStreaming: boolean }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0 shadow-sm" style={{ background: 'linear-gradient(135deg, rgba(77,108,248,0.15), rgba(77,108,248,0.05))' }}>
        <Bot className="w-4 h-4 text-indigo-400" />
      </div>
      <div className="flex-1 space-y-3 min-w-0">
        <div className="font-medium text-indigo-300">Agent</div>

        {/* Thinking */}
        {msg.thinking && <ThinkingBlock content={msg.thinking} />}

        {/* Tool trace */}
        {(msg.toolCalls?.length ?? 0) > 0 && (
          <ToolTrace toolCalls={msg.toolCalls!} toolResults={msg.toolResults ?? []} />
        )}

        {/* Main text */}
        {msg.content && (
          <div className="text-zinc-300 leading-relaxed rounded-2xl px-4 py-3" style={{ background: '#fff', boxShadow: 'var(--glass-shadow-sm, 0 2px 8px rgba(77,108,248,0.06))' }}>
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
  onInjectFile: (file: InjectedFile) => void;
  onRemoveFile: (id: string) => void;
  onToggleLeft?: () => void;
  onToggleRight?: () => void;
  leftOpen?: boolean;
  rightOpen?: boolean;
}

export function MiddlePane({ agent, injectedFiles, onInjectFile, onRemoveFile, onToggleLeft, onToggleRight, leftOpen, rightOpen }: MiddlePaneProps) {
  const { messages, isRunning, error, send, stop } = agent;
  const [input, setInput] = useState('');
  const [managingWs, setManagingWs] = useState<Workspace | null>(null);
  const online = useNetworkStatus();
  const { projects, workspaces, activeProject, selectProject, addProject, addWorkspace, removeProject, removeWorkspace, refresh: refreshProjects } = useProjectContext();
  const { user } = useAuthContext();

  // ── 附件选择器 & 技能选择器（共享 usePopoverPicker 逻辑）──
  const fetchFiles = useCallback(async () => {
    if (!activeProject) return [];
    const tree = await getFileTree(activeProject.id);
    return tree.filter((n: VFSNode) => n.type === 'file');
  }, [activeProject]);
  const fetchSkills = useCallback(() => getSkills(), []);
  const fileNameOf = useCallback((f: VFSNode) => f.name, []);
  const skillNameOf = useCallback((s: SkillInfo) => s.name, []);

  // 两个选择器互斥：打开一个时关闭另一个
  const skillPicker = usePopoverPicker(fetchSkills, skillNameOf);
  const filePicker = usePopoverPicker(fetchFiles, fileNameOf, skillPicker.close);
  // 重新绑定 skillPicker 的 onOtherClose（因为初始化时 filePicker 还不存在）
  const openSkillPicker = useCallback(() => { filePicker.close(); skillPicker.open(); }, [filePicker.close, skillPicker.open]);

  // 已注入文件 ID Set，O(1) 查找
  const injectedIds = useMemo(() => new Set(injectedFiles.map(f => f.id)), [injectedFiles]);

  const handlePickFile = useCallback((node: VFSNode) => {
    onInjectFile({ id: node.id, name: node.name, path: node.path, size: node.size });
    // 自动在输入框追加 @文件名 引用标记
    setInput(prev => {
      const tag = `@${node.name}`;
      if (prev.includes(tag)) return prev;
      return prev ? `${prev} ${tag} ` : `${tag} `;
    });
    filePicker.close();
  }, [onInjectFile, filePicker.close]);

  const handlePickSkill = useCallback((skill: SkillInfo) => {
    setInput(prev => `${prev}/${skill.name} `.trimStart());
    skillPicker.close();
  }, [skillPicker.close]);
  const scrollContainerRef = useRef<HTMLDivElement>(null);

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
    if (!activeProject) return;
    const el = getViewport();
    if (!el) return;
    const handler = handleScroll;
    el.addEventListener('scroll', handler, { passive: true });
    return () => el.removeEventListener('scroll', handler);
  }, [handleScroll, messages.length, activeProject]);

  const scrollRafRef = useRef(0);
  useEffect(() => {
    if (!activeProject || !isNearBottomRef.current) return;
    cancelAnimationFrame(scrollRafRef.current);
    scrollRafRef.current = requestAnimationFrame(() => {
      const el = getViewport();
      if (el) el.scrollTop = el.scrollHeight;
    });
    return () => cancelAnimationFrame(scrollRafRef.current);
  }, [messages, activeProject]);

  const handleSend = () => {
    const text = input.trim();
    if (!text || isRunning) return;
    setInput('');

    // 附件引用合并到现有项目上下文（不覆盖 project_name 等字段）
    let context: Record<string, unknown> | undefined;
    if (injectedFiles.length > 0) {
      context = {
        attached_files: injectedFiles.map(f => ({
          file_id: f.id,
          name: f.name,
          download_url: getFileDownloadUrl(f.id),
        })),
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
      {/* Header — z-20 确保下拉面板不被 Chat Area 遮挡 */}
      <div className="shrink-0 bg-zinc-900/80 backdrop-blur-sm relative z-20" style={{ boxShadow: '0 1px 3px rgba(77,108,248,0.06)' }}>
        <div className="h-14 flex items-center justify-between px-3">
          <div className="flex items-center gap-2">
            {onToggleLeft && leftOpen && (
              <button onClick={onToggleLeft} className="p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors" title="收起左侧面板">
                <PanelLeftClose className="w-4 h-4" />
              </button>
            )}
            <ProjectSelector
              projects={projects}
              workspaces={workspaces}
              activeProject={activeProject}
              userRole={user?.role ?? 'user'}
              onSelect={selectProject}
              onAdd={addProject}
              onAddWorkspace={addWorkspace}
              onDeleteProject={removeProject}
              onDeleteWorkspace={removeWorkspace}
              onManageMembers={setManagingWs}
            />
            <div className="w-px h-5" style={{ background: 'var(--glass-border, rgba(77,108,248,0.08))' }} />
            <div className={`w-2 h-2 rounded-full ${isRunning ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-600'}`} />
            <span className="font-medium text-zinc-100 text-sm">对话</span>
          </div>
        <div className="flex items-center gap-2">
          {agent.usage && (
            <span className="text-xs text-zinc-500 font-mono">
              {agent.usage.inputTokens.toLocaleString()} in / {agent.usage.outputTokens.toLocaleString()} out
              {agent.usage.costUsd > 0 && <span className="text-amber-400 ml-1.5">${agent.usage.costUsd.toFixed(4)}</span>}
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
        {/* Stage Pipeline — 仅当选中项目时显示 */}
        {activeProject && (
          <div style={{ boxShadow: 'inset 0 1px 0 rgba(77,108,248,0.06)' }}>
            <StagePipeline
              currentStage={activeProject.stage}
              projectId={activeProject.id}
              onStageChanged={refreshProjects}
            />
          </div>
        )}
      </div>

      {/* 没有选中项目时显示引导页 */}
      {!activeProject ? (
        <div className="flex-1 flex items-center justify-center">
          <div className="max-w-md text-center space-y-6 px-6">
            <div className="w-16 h-16 mx-auto rounded-2xl bg-indigo-600/10 border border-indigo-500/20 flex items-center justify-center">
              <FolderOpen className="w-8 h-8 text-indigo-400" />
            </div>
            <div className="space-y-2">
              <h2 className="text-xl font-semibold text-zinc-100">请先选择或创建项目</h2>
              <p className="text-sm text-zinc-400 leading-relaxed">
                {workspaces.length === 0
                  ? '当前没有工作空间，请从顶部下拉菜单创建工作空间和项目。'
                  : projects.length === 0
                    ? '已有工作空间但还没有项目，请从顶部下拉菜单创建项目。'
                    : '对话基于项目上下文展开，请从顶部下拉菜单选择一个项目开始。'}
              </p>
            </div>
            <span className="text-xs text-zinc-600">↑ 点击上方项目选择器</span>
          </div>
        </div>
      ) : (
        <>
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
                  <p className="text-lg">{activeProject.name}</p>
                  <p className="text-sm mt-1">{agent.sessionId ? '已加载项目上下文，发送消息继续对话' : '发送消息开始对话'}</p>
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
          <div className="p-4 shrink-0" style={{ background: 'var(--glass-bg, rgba(255,255,255,0.6))', backdropFilter: 'blur(16px)', WebkitBackdropFilter: 'blur(16px)', boxShadow: '0 -1px 3px rgba(77,108,248,0.06)' }}>
              {injectedFiles.length > 0 && (
                <div className="max-w-3xl mx-auto mb-2 flex flex-wrap gap-1.5">
                  {injectedFiles.map((f) => (
                    <span key={f.id} className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400 max-w-[200px]">
                      <Paperclip className="w-3 h-3 shrink-0" />
                      <span className="truncate" title={f.name}>{f.name}</span>
                      <button onClick={() => onRemoveFile(f.id)} className="ml-0.5 hover:text-red-400 shrink-0">&times;</button>
                    </span>
                  ))}
                </div>
              )}
            <div className="max-w-3xl mx-auto relative">
              <div className="relative rounded-xl border bg-white focus-within:ring-1 focus-within:ring-indigo-500 transition-all" style={{ borderColor: 'rgba(77,108,248,0.12)', boxShadow: 'var(--glass-shadow, 0 8px 32px rgba(77,108,248,0.08))' }}>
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
                <div className="flex items-center justify-between p-2 border-t border-zinc-800/50">
                  {/* 左侧：附件 + 技能 */}
                  <div className="flex items-center gap-1 relative">
                    <button
                      onClick={filePicker.open}
                      disabled={isRunning || !activeProject}
                      className="p-1.5 rounded-lg text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10 transition-colors disabled:opacity-40"
                      title="引用文件"
                    >
                      <Paperclip className="w-4 h-4" />
                    </button>
                    <button
                      onClick={openSkillPicker}
                      disabled={isRunning}
                      className="p-1.5 rounded-lg text-zinc-500 hover:text-amber-400 hover:bg-amber-500/10 transition-colors disabled:opacity-40"
                      title="使用技能"
                    >
                      <Zap className="w-4 h-4" />
                    </button>

                    {/* 点击外部关闭遮罩 */}
                    {(filePicker.isOpen || skillPicker.isOpen) && (
                      <div className="fixed inset-0 z-40" onClick={() => { filePicker.close(); skillPicker.close(); }} />
                    )}

                    {/* 附件选择弹出面板 */}
                    {filePicker.isOpen && (
                      <div className="absolute bottom-full left-0 mb-2 w-72 max-h-64 bg-white rounded-xl overflow-hidden z-50" style={{ border: '1px solid rgba(77,108,248,0.12)', boxShadow: '0 12px 40px rgba(77,108,248,0.12)' }}>
                        <div className="p-2 border-b border-zinc-800">
                          <div className="relative">
                            <Search className="absolute left-2 top-2 h-3.5 w-3.5 text-zinc-500" />
                            <input
                              value={filePicker.search}
                              onChange={(e) => filePicker.setSearch(e.target.value)}
                              placeholder="搜索文件..."
                              className="w-full pl-7 pr-2 py-1.5 bg-zinc-800 border border-zinc-700 rounded-md text-xs text-zinc-200 placeholder:text-zinc-500 focus:outline-none focus:border-indigo-500"
                              autoFocus
                            />
                          </div>
                        </div>
                        <div className="overflow-y-auto max-h-48 p-1">
                          {filePicker.loading ? (
                            <div className="flex items-center justify-center py-4 text-zinc-500 text-xs"><Loader2 className="w-4 h-4 animate-spin mr-1.5" /> 加载中...</div>
                          ) : filePicker.error ? (
                            <div className="text-center py-4 text-red-400 text-xs">{filePicker.error}</div>
                          ) : filePicker.filtered.length === 0 ? (
                            <div className="text-center py-4 text-zinc-500 text-xs">暂无文件</div>
                          ) : (
                            filePicker.filtered.map(f => (
                              <button
                                key={f.id}
                                onClick={() => handlePickFile(f)}
                                disabled={injectedIds.has(f.id)}
                                className="w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-left text-xs hover:bg-zinc-800 transition-colors disabled:opacity-40"
                              >
                                <FileText className="w-3.5 h-3.5 text-zinc-500 shrink-0" />
                                <span className="text-zinc-300 truncate flex-1">{f.name}</span>
                                {injectedIds.has(f.id) && <span className="text-[10px] text-emerald-500 shrink-0">已引用</span>}
                              </button>
                            ))
                          )}
                        </div>
                      </div>
                    )}

                    {/* 技能选择弹出面板 */}
                    {skillPicker.isOpen && (
                      <div className="absolute bottom-full left-0 mb-2 w-72 max-h-64 bg-white rounded-xl overflow-hidden z-50" style={{ border: '1px solid rgba(77,108,248,0.12)', boxShadow: '0 12px 40px rgba(77,108,248,0.12)' }}>
                        <div className="p-2 border-b border-zinc-800">
                          <div className="relative">
                            <Search className="absolute left-2 top-2 h-3.5 w-3.5 text-zinc-500" />
                            <input
                              value={skillPicker.search}
                              onChange={(e) => skillPicker.setSearch(e.target.value)}
                              placeholder="搜索技能..."
                              className="w-full pl-7 pr-2 py-1.5 bg-zinc-800 border border-zinc-700 rounded-md text-xs text-zinc-200 placeholder:text-zinc-500 focus:outline-none focus:border-indigo-500"
                              autoFocus
                            />
                          </div>
                        </div>
                        <div className="overflow-y-auto max-h-48 p-1">
                          {skillPicker.loading ? (
                            <div className="flex items-center justify-center py-4 text-zinc-500 text-xs"><Loader2 className="w-4 h-4 animate-spin mr-1.5" /> 加载中...</div>
                          ) : skillPicker.error ? (
                            <div className="text-center py-4 text-red-400 text-xs">{skillPicker.error}</div>
                          ) : skillPicker.filtered.length === 0 ? (
                            <div className="text-center py-4 text-zinc-500 text-xs">暂无技能</div>
                          ) : (
                            skillPicker.filtered.map(s => (
                              <button
                                key={s.name}
                                onClick={() => handlePickSkill(s)}
                                className="w-full flex items-start gap-2 px-2 py-1.5 rounded-md text-left hover:bg-zinc-800 transition-colors"
                              >
                                <Zap className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
                                <div className="flex-1 min-w-0">
                                  <div className="text-xs text-zinc-300 font-medium truncate">{s.name}</div>
                                  {s.description && <div className="text-[10px] text-zinc-500 truncate">{s.description}</div>}
                                </div>
                              </button>
                            ))
                          )}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* 右侧：发送/停止 */}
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
                      className="h-8 w-8 text-white rounded-full transition-all disabled:opacity-50 shadow-md hover:shadow-lg"
                      style={{ background: 'linear-gradient(135deg, #4d6cf8, #7b93ff)' }}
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
        </>
      )}
      <WorkspaceMembersModal workspace={managingWs} onClose={() => setManagingWs(null)} />
    </div>
  );
}
