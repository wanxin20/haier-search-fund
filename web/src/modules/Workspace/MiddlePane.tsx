import React, { useState, useRef, useEffect, useCallback, memo } from 'react';
import { Send, Paperclip, Bot, User, Square, PanelLeftClose, PanelRightClose, WifiOff, FolderOpen } from 'lucide-react';
import type { InjectedFile } from './Workspace';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Button } from '../../components/ui/button';
import { useAgent, type ChatMessage, type ToolCallEvent, type ToolResultEvent } from '../../hooks/useAgent';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';
import { MarkdownContent } from '../../components/MarkdownContent';
import { useNetworkStatus } from '../../hooks/useNetworkStatus';
import { ToolTrace } from '../../components/ToolTrace';
import ProjectSelector from '../../components/ProjectSelector';
import { StagePipeline } from '../../components/StagePipeline';
import { useProjectContext } from '../../contexts/ProjectContext';
import { useAuthContext } from '../../contexts/AuthContext';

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
  const { projects, workspaces, activeProject, selectProject, addProject, addWorkspace, removeProject, removeWorkspace, refresh: refreshProjects } = useProjectContext();
  const { user } = useAuthContext();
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
      {/* Header — z-20 确保下拉面板不被 Chat Area 遮挡 */}
      <div className="border-b border-zinc-800 shrink-0 bg-zinc-900/80 backdrop-blur-sm relative z-20">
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
            />
            <div className="w-px h-5 bg-zinc-800" />
            <div className={`w-2 h-2 rounded-full ${isRunning ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-600'}`} />
            <span className="font-medium text-zinc-100 text-sm">对话</span>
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
        {/* Stage Pipeline — 仅当选中项目时显示 */}
        {activeProject && (
          <div className="border-t border-zinc-800/50">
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
        </>
      )}
    </div>
  );
}
