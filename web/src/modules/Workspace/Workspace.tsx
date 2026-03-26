import { useState, useCallback, useEffect } from 'react';
import { useAgent } from '../../hooks/useAgent';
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
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(true);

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
    <div className="flex-1 flex h-full overflow-hidden bg-zinc-950">
      {/* Left Panel */}
      {leftOpen && (
        <div className="w-80 border-r border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
          <LeftPane onInjectFile={handleInjectFile} />
        </div>
      )}

      {/* Left toggle (when panel is collapsed) */}
      {!leftOpen && (
        <button
          onClick={() => setLeftOpen(true)}
          className="self-start mt-3 ml-1 p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors shrink-0"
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

      {/* Right toggle (when panel is collapsed) */}
      {!rightOpen && (
        <button
          onClick={() => setRightOpen(true)}
          className="self-start mt-3 mr-1 p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors shrink-0"
          title="展开右侧面板"
        >
          <PanelRightOpen className="w-4 h-4" />
        </button>
      )}

      {/* Right Panel */}
      {rightOpen && (
        <div className="w-96 border-l border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
          <RightPane messages={agent.messages} />
        </div>
      )}
    </div>
  );
}
