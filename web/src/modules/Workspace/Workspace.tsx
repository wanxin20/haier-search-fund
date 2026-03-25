import { useAgent } from '../../hooks/useAgent';
import { LeftPane } from './LeftPane';
import { MiddlePane } from './MiddlePane';
import { RightPane } from './RightPane';

export function Workspace() {
  const agent = useAgent('default');

  return (
    <div className="flex-1 flex h-full overflow-hidden bg-zinc-950">
      {/* Left Pane: Context & Data */}
      <div className="w-80 border-r border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
        <LeftPane />
      </div>

      {/* Middle Pane: Chat Interface */}
      <div className="flex-1 flex flex-col min-w-0 bg-zinc-950 shadow-2xl z-10">
        <MiddlePane agent={agent} />
      </div>

      {/* Right Pane: Skills & Artifacts */}
      <div className="w-96 border-l border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
        <RightPane messages={agent.messages} />
      </div>
    </div>
  );
}
