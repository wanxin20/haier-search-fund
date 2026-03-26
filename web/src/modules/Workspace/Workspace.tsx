import { useState, useCallback } from 'react';
import { useAgent } from '../../hooks/useAgent';
import { LeftPane } from './LeftPane';
import { MiddlePane } from './MiddlePane';
import { RightPane } from './RightPane';
import { PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen } from 'lucide-react';

export interface InjectedFile {
  name: string;
  path: string;
  content: string;
}

export function Workspace() {
  const agent = useAgent('default');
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

      {/* Middle Panel */}
      <div className="flex-1 flex flex-col min-w-0 bg-zinc-950 shadow-2xl z-10 relative">
        {/* Panel toggle buttons */}
        <div className="absolute top-3 left-3 z-20 flex gap-1">
          <button
            onClick={() => setLeftOpen(!leftOpen)}
            className="p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
            title={leftOpen ? '收起左侧面板' : '展开左侧面板'}
          >
            {leftOpen ? <PanelLeftClose className="w-4 h-4" /> : <PanelLeftOpen className="w-4 h-4" />}
          </button>
        </div>
        <div className="absolute top-3 right-3 z-20 flex gap-1">
          <button
            onClick={() => setRightOpen(!rightOpen)}
            className="p-1.5 rounded-md text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
            title={rightOpen ? '收起右侧面板' : '展开右侧面板'}
          >
            {rightOpen ? <PanelRightClose className="w-4 h-4" /> : <PanelRightOpen className="w-4 h-4" />}
          </button>
        </div>

        <MiddlePane agent={agent} injectedFiles={injectedFiles} onRemoveFile={handleRemoveFile} />
      </div>

      {/* Right Panel */}
      {rightOpen && (
        <div className="w-96 border-l border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
          <RightPane messages={agent.messages} />
        </div>
      )}
    </div>
  );
}
