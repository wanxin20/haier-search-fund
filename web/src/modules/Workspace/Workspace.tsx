import { useState, useCallback } from 'react';
import { useAgent } from '../../hooks/useAgent';
import { LeftPane } from './LeftPane';
import { MiddlePane } from './MiddlePane';
import { RightPane } from './RightPane';

export interface InjectedFile {
  name: string;
  path: string;
  content: string;
}

export function Workspace() {
  const agent = useAgent('default');
  const [injectedFiles, setInjectedFiles] = useState<InjectedFile[]>([]);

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
      <div className="w-80 border-r border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
        <LeftPane onInjectFile={handleInjectFile} />
      </div>
      <div className="flex-1 flex flex-col min-w-0 bg-zinc-950 shadow-2xl z-10">
        <MiddlePane agent={agent} injectedFiles={injectedFiles} onRemoveFile={handleRemoveFile} />
      </div>
      <div className="w-96 border-l border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
        <RightPane messages={agent.messages} />
      </div>
    </div>
  );
}
