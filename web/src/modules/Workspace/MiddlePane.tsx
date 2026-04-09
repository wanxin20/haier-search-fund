import React, { useState, useCallback, useMemo, useRef } from 'react';
import { Send, Paperclip, Bot, Square, PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, WifiOff, FolderOpen, Zap, FileText, Search, Loader2 } from 'lucide-react';
import type { InjectedFile } from './Workspace';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Button } from '../../components/ui/button';
import { useAgent } from '../../hooks/useAgent';
import { usePopoverPicker } from '../../hooks/usePopoverPicker';
import { useNetworkStatus } from '../../hooks/useNetworkStatus';
import { useScrollAreaAutoScroll } from '../../hooks/useAutoScroll';
import { getFileTree, type VFSNode, getFileDownloadUrl } from '../../lib/cloud-api';
import { VFS_DRAG_TYPE, parseVfsDrag } from './FileTreeNode';
import { getSkills, type SkillInfo } from '../../lib/api';
import ProjectSelector from '../../components/ProjectSelector';
import { useProjectContext } from '../../contexts/ProjectContext';
import { useAuthContext } from '../../contexts/AuthContext';
import { UserBubble, AssistantBubble, StreamingStatus } from './MessageBubbles';

// ── Main Component ──

interface MiddlePaneProps {
  agent: ReturnType<typeof useAgent>;
  injectedFiles: InjectedFile[];
  onInjectFile: (file: InjectedFile) => void;
  onRemoveFile: (id: string) => void;
  onClearFiles: () => void;
  onToggleLeft?: () => void;
  onToggleRight?: () => void;
  leftOpen?: boolean;
  rightOpen?: boolean;
}

export function MiddlePane({ agent, injectedFiles, onInjectFile, onRemoveFile, onClearFiles, onToggleLeft, onToggleRight, leftOpen, rightOpen }: MiddlePaneProps) {
  const { messages, isRunning, error, send, stop, statusText } = agent;
  const [input, setInput] = useState('');
  const online = useNetworkStatus();
  const { projects, activeProject, selectProject, addProject, removeProject, refresh: refreshProjects } = useProjectContext();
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

  const appendFileTag = useCallback((name: string) => {
    setInput(prev => {
      const tag = `@${name}`;
      if (prev.includes(tag)) return prev;
      return prev ? `${prev} ${tag} ` : `${tag} `;
    });
  }, []);

  const handlePickFile = useCallback((node: VFSNode) => {
    onInjectFile({ id: node.id, name: node.name, path: node.path, size: node.size });
    appendFileTag(node.name);
    filePicker.close();
  }, [onInjectFile, appendFileTag, filePicker.close]);

  const handlePickSkill = useCallback((skill: SkillInfo) => {
    setInput(prev => `${prev}/${skill.name} `.trimStart());
    skillPicker.close();
  }, [skillPicker.close]);
  const { containerRef: scrollContainerRef, scrollToBottom } = useScrollAreaAutoScroll([messages], !!activeProject);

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
    if (injectedFiles.length > 0) onClearFiles();
    scrollToBottom();
  };

  // ── 拖拽文件引用到对话区 ──
  const [chatDragOver, setChatDragOver] = useState(false);
  const dragCounter = useRef(0);

  const onChatDragEnter = useCallback((e: React.DragEvent) => {
    if (e.dataTransfer.types.includes(VFS_DRAG_TYPE)) {
      e.preventDefault();
      dragCounter.current++;
      setChatDragOver(true);
    }
  }, []);

  const onChatDragOver = useCallback((e: React.DragEvent) => {
    if (e.dataTransfer.types.includes(VFS_DRAG_TYPE)) {
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
    }
  }, []);

  const onChatDragLeave = useCallback(() => {
    dragCounter.current--;
    if (dragCounter.current <= 0) {
      dragCounter.current = 0;
      setChatDragOver(false);
    }
  }, []);

  const onChatDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    dragCounter.current = 0;
    setChatDragOver(false);
    const payload = parseVfsDrag(e.dataTransfer);
    if (!payload) return;
    onInjectFile(payload);
    appendFileTag(payload.name);
  }, [onInjectFile, appendFileTag]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      handleSend();
    }
  };

  const lastMsg = messages[messages.length - 1];
  const streamingIndicator = isRunning ? (
    lastMsg?.role === 'assistant' ? (
      <div className="max-w-3xl mx-auto mb-2"><StreamingStatus msg={lastMsg} /></div>
    ) : (
      <div className="max-w-3xl mx-auto mb-2 flex items-center gap-2 text-xs text-indigo-500">
        <Loader2 className="w-3.5 h-3.5 animate-spin" />
        <span>{statusText || '正在准备...'}</span>
      </div>
    )
  ) : null;

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 relative">
      {/* Header — z-20 确保下拉面板不被 Chat Area 遮挡 */}
      <div className="shrink-0 bg-zinc-900/80 backdrop-blur-sm relative z-20" style={{ boxShadow: '0 1px 3px rgba(77,108,248,0.06)' }}>
        <div className="h-14 flex items-center justify-between px-3">
          <div className="flex items-center gap-2">
            {onToggleLeft && (
              <button onClick={onToggleLeft} className="p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors" title={leftOpen ? '收起左侧面板' : '展开左侧面板'}>
                {leftOpen ? <PanelLeftClose className="w-4 h-4" /> : <PanelLeftOpen className="w-4 h-4" />}
              </button>
            )}
            <ProjectSelector
              projects={projects}
              activeProject={activeProject}
              userRole={user?.role ?? 'user'}
              onSelect={selectProject}
              onAdd={addProject}
              onDeleteProject={removeProject}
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
          {onToggleRight && (
            <button onClick={onToggleRight} className="p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors" title={rightOpen ? '收起右侧面板' : '展开右侧面板'}>
              {rightOpen ? <PanelRightClose className="w-4 h-4" /> : <PanelRightOpen className="w-4 h-4" />}
            </button>
          )}
        </div>
        </div>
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
                {projects.length === 0
                    ? '当前没有项目，请从顶部下拉菜单创建项目。'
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
          <div
            className={`p-4 shrink-0 backdrop-blur-lg transition-colors ${chatDragOver ? 'ring-2 ring-indigo-500 ring-inset rounded-t-lg bg-indigo-500/5' : ''}`}
            style={{ background: 'var(--glass-bg, rgba(255,255,255,0.6))', boxShadow: '0 -1px 3px rgba(77,108,248,0.06)' }}
            onDragEnter={onChatDragEnter}
            onDragOver={onChatDragOver}
            onDragLeave={onChatDragLeave}
            onDrop={onChatDrop}
          >
              {isRunning && streamingIndicator}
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
              <div className="relative rounded-2xl border bg-white focus-within:ring-1 focus-within:ring-indigo-500/40 focus-within:border-indigo-500/30 transition-all" style={{ borderColor: 'rgba(77,108,248,0.12)', boxShadow: 'var(--glass-shadow, 0 4px 16px rgba(77,108,248,0.06))' }}>
                <textarea
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={isRunning ? '可以继续输入下一个问题...' : '发送消息给 Agent...'}
                  className="w-full bg-transparent border-0 focus:ring-0 resize-none px-4 py-2.5 text-zinc-100 placeholder:text-zinc-400 min-h-[44px] max-h-[160px] text-sm leading-relaxed"
                  rows={1}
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
                      <div className="absolute bottom-full left-0 mb-2 w-72 max-h-64 bg-white rounded-xl overflow-hidden z-50 glass-popover">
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
                      <div className="absolute bottom-full left-0 mb-2 w-72 max-h-64 bg-white rounded-xl overflow-hidden z-50 glass-popover">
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
    </div>
  );
}
