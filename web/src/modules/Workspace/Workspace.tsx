import { useState, useCallback, useEffect } from 'react';
import { useAgent } from '../../hooks/useAgent';
import { useKeyboardShortcuts } from '../../hooks/useKeyboardShortcuts';
import { useProjectContext } from '../../contexts/ProjectContext';
import { LeftPane } from './LeftPane';
import { MiddlePane } from './MiddlePane';
import { RightPane } from './RightPane';
import { PanelLeftOpen, PanelRightOpen } from 'lucide-react';

export interface InjectedFile {
  name: string;
  path: string;
  content: string;
}

export function Workspace() {
  const { activeProject } = useProjectContext();
  const agent = useAgent(activeProject?.id ?? 'default');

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

  useKeyboardShortcuts({
    'ctrl+n': () => agent.clear(),
    'ctrl+/': () => setLeftOpen(prev => !prev),
    'ctrl+.': () => setRightOpen(prev => !prev),
  });

  const handleInjectFile = useCallback((file: InjectedFile) => {
    setInjectedFiles((prev) => {
      if (prev.some((f) => f.path === file.path)) return prev;
      return [...prev, file];
    });
  }, []);

  const handleRemoveFile = useCallback((path: string) => {
    setInjectedFiles((prev) => prev.filter((f) => f.path !== path));
  }, []);

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden bg-zinc-950">
      {/* Mobile top bar — visible only below lg breakpoint */}
      <div className="lg:hidden flex items-center gap-2 p-2 border-b border-zinc-800 shrink-0">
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

      {/* Main content row */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Panel */}
        {leftOpen && (
          <>
            {/* Mobile overlay backdrop */}
            <div
              className="lg:hidden fixed inset-0 z-40 bg-black/50"
              onClick={() => setLeftOpen(false)}
            />
            {/* Panel itself: overlay on mobile, inline on lg+ */}
            <div className="fixed inset-y-0 left-0 z-50 lg:relative lg:inset-y-auto lg:left-auto lg:z-auto w-80 border-r border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
              <LeftPane onInjectFile={handleInjectFile} />
            </div>
          </>
        )}

        {/* Left toggle (when panel is collapsed) — desktop only */}
        {!leftOpen && (
          <button
            onClick={() => setLeftOpen(true)}
            className="hidden lg:flex self-start mt-3 ml-1 p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors shrink-0"
            title="展开左侧面板"
          >
            <PanelLeftOpen className="w-4 h-4" />
          </button>
        )}

        {/* Middle Panel */}
        <div className="flex-1 flex flex-col min-w-0 bg-zinc-950 shadow-2xl z-10">
          <MiddlePane
            agent={agent}
            injectedFiles={injectedFiles}
            onRemoveFile={handleRemoveFile}
            onToggleLeft={() => setLeftOpen(!leftOpen)}
            onToggleRight={() => setRightOpen(!rightOpen)}
            leftOpen={leftOpen}
            rightOpen={rightOpen}
          />
        </div>

        {/* Right toggle (when panel is collapsed) — desktop only */}
        {!rightOpen && (
          <button
            onClick={() => setRightOpen(true)}
            className="hidden xl:flex self-start mt-3 mr-1 p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors shrink-0"
            title="展开右侧面板"
          >
            <PanelRightOpen className="w-4 h-4" />
          </button>
        )}

        {/* Right Panel */}
        {rightOpen && (
          <>
            {/* Mobile overlay backdrop */}
            <div
              className="xl:hidden fixed inset-0 z-40 bg-black/50"
              onClick={() => setRightOpen(false)}
            />
            {/* Panel itself: overlay on mobile, inline on xl+ */}
            <div className="fixed inset-y-0 right-0 z-50 xl:relative xl:inset-y-auto xl:right-auto xl:z-auto w-96 border-l border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
              <RightPane messages={agent.messages} />
            </div>
          </>
        )}
      </div>
    </div>
  );
}
