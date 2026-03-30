import { useState, useMemo } from 'react';
import { Check, ChevronRight, ChevronDown, Loader2 } from 'lucide-react';
import type { ToolCallEvent, ToolResultEvent } from '../hooks/useAgent';

interface ToolTraceProps {
  toolCalls: ToolCallEvent[];
  toolResults: ToolResultEvent[];
  /** 外层 margin 类名，默认 ml-12（Workspace 对话气泡缩进） */
  className?: string;
}

export function ToolTrace({ toolCalls, toolResults, className = 'ml-12' }: ToolTraceProps) {
  const [expanded, setExpanded] = useState(false);
  if (toolCalls.length === 0) return null;

  const resultMap = useMemo(() => new Map(toolResults.map((r) => [r.call_id, r])), [toolResults]);

  return (
    <div className={`${className} border border-zinc-800 rounded-lg bg-zinc-900/50 overflow-hidden`} aria-label="工具调用详情">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between p-3 hover:bg-zinc-800/50 transition-colors text-sm text-zinc-400"
      >
        <div className="flex items-center gap-2">
          {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          <span className="font-mono">智能体编排追踪 ({toolCalls.length} 步)</span>
        </div>
      </button>

      {expanded && (
        <div className="p-4 border-t border-zinc-800 space-y-3 font-mono text-xs text-zinc-400 bg-black/20">
          {toolCalls.map((tc) => {
            const result = resultMap.get(tc.call_id);
            const done = !!result;
            return (
              <div key={tc.call_id} className="flex items-start gap-3">
                {done ? (
                  <Check className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                ) : (
                  <Loader2 className="w-4 h-4 text-amber-500 animate-spin shrink-0 mt-0.5" />
                )}
                <div>
                  <span className={done ? 'text-emerald-400' : 'text-amber-400'}>[{tc.tool}]</span>
                  <div className="text-zinc-400 mt-1">
                    {done ? (
                      <>
                        {result!.output.slice(0, 200)}
                        {result!.output.length > 200 && <span className="text-zinc-600"> …({result!.output.length} 字符)</span>}
                      </>
                    ) : '执行中...'}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
