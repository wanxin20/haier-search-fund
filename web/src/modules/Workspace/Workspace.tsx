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
  /** VFS 文件 ID */
  id: string;
  name: string;
  path: string;
  /** 文件大小（字节） */
  size: number | null;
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

  // 切换对话或切换项目时清空引用文件
  useEffect(() => {
    setInjectedFiles([]);
  }, [agent.sessionId, projectId]);

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden bg-zinc-950 relative" style={{ background: 'var(--th-page-gradient, #fff)' }}>
      {/* Mobile top bar — visible only below lg breakpoint */}
      <div className="lg:hidden flex items-center gap-2 p-2 shrink-0" style={{ boxShadow: 'var(--th-divider-shadow)' }}>
        <button
          onClick={() => setLeftOpen(!leftOpen)}
          className="p-2 rounded-lg hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200 transition-colors"
          title="切换左侧面板"
        >
          <PanelLeftOpen className="w-4 h-4" />
        </button>
        <span className="text-xs text-zinc-500 flex-1 text-center">Haier Agent</span>
        <button
          onClick={() => setRightOpen(!rightOpen)}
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
            <div className="fixed inset-y-0 left-0 z-50 w-80 flex flex-col shrink-0" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
              <LeftPane
                onInjectFile={handleInjectFile}
                injectedFiles={injectedFiles}
                usage={agent.usage}
                projectId={projectId}
                userId={userId}
                currentSessionId={agent.sessionId}
                onSwitchSession={agent.switchSession}
                onNewSession={agent.newSession}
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
            onToggleLeft={() => setLeftOpen(!leftOpen)}
            onToggleRight={() => setRightOpen(!rightOpen)}
            leftOpen={leftOpen}
            rightOpen={rightOpen}
          />
        </div>
        {rightOpen && (
          <>
            <div className="fixed inset-0 z-40 bg-black/30 backdrop-blur-sm" onClick={() => setRightOpen(false)} />
            <div className="fixed inset-y-0 right-0 z-50 w-96 flex flex-col shrink-0" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
              <RightPane messages={agent.messages} projectId={projectId} />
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
                <div className="h-full flex flex-col overflow-hidden" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
                  <LeftPane
                    onInjectFile={handleInjectFile}
                    injectedFiles={injectedFiles}
                    usage={agent.usage}
                    projectId={projectId}
                    userId={userId}
                    currentSessionId={agent.sessionId}
                    onSwitchSession={agent.switchSession}
                    onNewSession={agent.newSession}
                  />
                </div>
              </Panel>
              <Separator className="w-1 hover:w-1.5 bg-transparent hover:bg-[rgba(77,108,248,0.2)] transition-all cursor-col-resize group flex items-center justify-center">
                <div className="w-px h-8 bg-[rgba(77,108,248,0.15)] group-hover:bg-[rgba(77,108,248,0.4)] rounded-full transition-colors" />
              </Separator>
            </>
          )}

          <Panel id="middle" minSize="20%">
            <div className="h-full flex flex-col min-w-0">
              <MiddlePane
                agent={agent}
                injectedFiles={injectedFiles}
                onInjectFile={handleInjectFile}
                onRemoveFile={handleRemoveFile}
                onToggleLeft={() => setLeftOpen(!leftOpen)}
                onToggleRight={() => setRightOpen(!rightOpen)}
                leftOpen={leftOpen}
                rightOpen={rightOpen}
              />
            </div>
          </Panel>

          {rightOpen && (
            <>
              <Separator className="w-1 hover:w-1.5 bg-transparent hover:bg-[rgba(77,108,248,0.2)] transition-all cursor-col-resize group flex items-center justify-center">
                <div className="w-px h-8 bg-[rgba(77,108,248,0.15)] group-hover:bg-[rgba(77,108,248,0.4)] rounded-full transition-colors" />
              </Separator>
              <Panel id="right" defaultSize="20%" minSize="15%">
                <div className="h-full flex flex-col overflow-hidden" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
                  <RightPane messages={agent.messages} projectId={projectId} />
                </div>
              </Panel>
            </>
          )}
        </Group>

        {/* Collapse toggle buttons */}
        {!leftOpen && (
          <button
            onClick={() => setLeftOpen(true)}
            className="absolute left-[68px] top-3 z-20 p-1.5 rounded-md text-[var(--th-text-muted)] hover:text-[var(--th-text-primary)] hover:bg-[var(--th-bg-elevated)] transition-colors"
            title="展开左侧面板"
          >
            <PanelLeftOpen className="w-4 h-4" />
          </button>
        )}
        {!rightOpen && (
          <button
            onClick={() => setRightOpen(true)}
            className="absolute right-2 top-3 z-20 p-1.5 rounded-md text-[var(--th-text-muted)] hover:text-[var(--th-text-primary)] hover:bg-[var(--th-bg-elevated)] transition-colors"
            title="展开右侧面板"
          >
            <PanelRightOpen className="w-4 h-4" />
          </button>
        )}
      </div>
    </div>
  );
}
