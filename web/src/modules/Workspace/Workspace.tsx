import { useState, useCallback, useEffect } from 'react';
import { Group, Panel, Separator, useDefaultLayout } from 'react-resizable-panels';
import { useAgent } from '../../hooks/useAgent';
import { useKeyboardShortcuts } from '../../hooks/useKeyboardShortcuts';
import { useProjectContext } from '../../contexts/ProjectContext';
import { useAuthContext } from '../../contexts/AuthContext';
import { LeftPane } from './LeftPane';
import { MiddlePane } from './MiddlePane';
import { RightPane } from './RightPane';
import { PanelLeftOpen, PanelRightOpen } from 'lucide-react';

export interface InjectedFile {
  id: string;
  name: string;
  /** 云端文件为 VFS 路径，本地文件为本地文件系统路径 */
  path: string;
  size: number | null;
  /** 'cloud' = 云端 VFS 文件, 'local' = 本地文件 */
  source: 'cloud' | 'local';
}

export function Workspace() {
  const { activeProject } = useProjectContext();
  const { user } = useAuthContext();
  const userId = user?.id ?? '';
  const projectId = activeProject?.id ?? 'default';
  const agent = useAgent(projectId, userId);

  useEffect(() => {
    if (activeProject) {
      agent.setContext({
        project_name: activeProject.name,
        project_stage: activeProject.stage,
        project_industry: (activeProject.settings as Record<string, unknown>)?.industry,
      });
    }
  }, [activeProject, agent.setContext]);

  const [injectedFiles, setInjectedFiles] = useState<InjectedFile[]>([]);
  const [leftOpen, setLeftOpen] = useState(() => window.innerWidth >= 1024);
  const [rightOpen, setRightOpen] = useState(() => window.innerWidth >= 1280);

  /* 持久化面板布局到 localStorage */
  const { defaultLayout, onLayoutChanged } = useDefaultLayout({
    id: 'workspace-panel-layout',
  });

  useKeyboardShortcuts({
    'ctrl+/': () => setLeftOpen(prev => !prev),
    'ctrl+.': () => setRightOpen(prev => !prev),
  });

  const handleInjectFile = useCallback((file: InjectedFile) => {
    setInjectedFiles((prev) => {
      if (prev.some((f) => f.id === file.id)) return prev;
      return [...prev, file];
    });
  }, []);

  const handleRemoveFile = useCallback((id: string) => {
    setInjectedFiles((prev) => prev.filter((f) => f.id !== id));
  }, []);

  const handleClearFiles = useCallback(() => {
    setInjectedFiles([]);
  }, []);

  const toggleLeft = useCallback(() => setLeftOpen(prev => !prev), []);
  const toggleRight = useCallback(() => setRightOpen(prev => !prev), []);

  // 切换对话或切换项目时清空引用文件
  useEffect(() => {
    setInjectedFiles([]);
  }, [agent.sessionId, projectId]);

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden relative" style={{ background: 'var(--page-bg)', padding: '16px' }}>
      {/* Mobile top bar — visible only below lg breakpoint */}
      <div className="lg:hidden flex items-center gap-2 p-2 shrink-0" style={{ boxShadow: 'var(--th-divider-shadow)' }}>
        <button
          onClick={toggleLeft}
          className="p-2 rounded-lg hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200 transition-colors"
          title="切换左侧面板"
        >
          <PanelLeftOpen className="w-4 h-4" />
        </button>
        <span className="text-xs text-zinc-500 flex-1 text-center">newclaw</span>
        <button
          onClick={toggleRight}
          className="p-2 rounded-lg hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200 transition-colors"
          title="切换右侧面板"
        >
          <PanelRightOpen className="w-4 h-4" />
        </button>
      </div>

      {/* Mobile content — overlay panels, visible below lg */}
      <div className="lg:hidden flex-1 flex overflow-hidden">
        {leftOpen && (
          <>
            <div className="fixed inset-0 z-40 bg-black/30 backdrop-blur-sm" onClick={() => setLeftOpen(false)} />
            <div className="fixed inset-y-0 left-0 z-50 w-80 flex flex-col shrink-0" style={{ background: 'var(--card-bg)' }}>
              <LeftPane
                onInjectFile={handleInjectFile}
                injectedFiles={injectedFiles}
                usage={agent.usage}
                projectId={projectId}
                userId={userId}
                currentSessionId={agent.sessionId}
                isRunning={agent.isRunning}
                onSwitchSession={agent.switchSession}
                onNewSession={agent.newSession}
                onToggleLeft={toggleLeft}
              />
            </div>
          </>
        )}
        <div className="flex-1 flex flex-col min-w-0">
          <MiddlePane
            agent={agent}
            injectedFiles={injectedFiles}
            onInjectFile={handleInjectFile}
            onRemoveFile={handleRemoveFile}
            onClearFiles={handleClearFiles}
            onToggleLeft={toggleLeft}
            onToggleRight={toggleRight}
            leftOpen={leftOpen}
            rightOpen={rightOpen}
          />
        </div>
        {rightOpen && (
          <>
            <div className="fixed inset-0 z-40 bg-black/30 backdrop-blur-sm" onClick={() => setRightOpen(false)} />
            <div className="fixed inset-y-0 right-0 z-50 w-96 flex flex-col shrink-0" style={{ background: 'var(--card-bg)' }}>
              <RightPane messages={agent.messages} projectId={projectId} onToggleRight={toggleRight} />
            </div>
          </>
        )}
      </div>

      {/* Desktop content — resizable panels, visible at lg+ */}
      <div className="hidden lg:flex flex-1 overflow-hidden">
        <Group orientation="horizontal" defaultLayout={defaultLayout} onLayoutChanged={onLayoutChanged}>
          {leftOpen && (
            <>
              <Panel id="left" defaultSize="20%" minSize="18%" maxSize="35%">
                <div
                  className="h-full flex flex-col overflow-hidden rounded-2xl"
                  style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}
                >
                  <LeftPane
                    onInjectFile={handleInjectFile}
                    injectedFiles={injectedFiles}
                    usage={agent.usage}
                    projectId={projectId}
                    userId={userId}
                    currentSessionId={agent.sessionId}
                    isRunning={agent.isRunning}
                    onSwitchSession={agent.switchSession}
                    onNewSession={agent.newSession}
                    onToggleLeft={toggleLeft}
                  />
                </div>
              </Panel>
              <Separator className="w-4 bg-transparent transition-all cursor-col-resize group flex items-center justify-center">
                <div className="w-0.5 h-8 bg-transparent group-hover:bg-white/50 rounded-full transition-colors" />
              </Separator>
            </>
          )}

          <Panel id="middle" minSize="20%">
            <div
              className="h-full flex flex-col min-w-0 overflow-hidden rounded-2xl"
              style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}
            >
              <MiddlePane
                agent={agent}
                injectedFiles={injectedFiles}
                onInjectFile={handleInjectFile}
                onRemoveFile={handleRemoveFile}
                onClearFiles={handleClearFiles}
                onToggleLeft={toggleLeft}
                onToggleRight={toggleRight}
                leftOpen={leftOpen}
                rightOpen={rightOpen}
              />
            </div>
          </Panel>

          {rightOpen && (
            <>
              <Separator className="w-4 bg-transparent transition-all cursor-col-resize group flex items-center justify-center">
                <div className="w-0.5 h-8 bg-transparent group-hover:bg-white/50 rounded-full transition-colors" />
              </Separator>
              <Panel id="right" defaultSize="20%" minSize="15%">
                <div
                  className="h-full flex flex-col overflow-hidden rounded-2xl"
                  style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}
                >
                  <RightPane messages={agent.messages} projectId={projectId} onToggleRight={toggleRight} />
                </div>
              </Panel>
            </>
          )}
        </Group>

      </div>
    </div>
  );
}
