import { useState, useMemo } from 'react';
import { Check, ChevronRight, ChevronDown, Loader2, Wrench } from 'lucide-react';
import type { ToolCallEvent, ToolResultEvent } from '../hooks/useAgent';

interface ToolTraceProps {
  toolCalls: ToolCallEvent[];
  toolResults: ToolResultEvent[];
  /** 外层额外类名 */
  className?: string;
}

export function ToolTrace({ toolCalls, toolResults, className = '' }: ToolTraceProps) {
  const [expanded, setExpanded] = useState(false);
  if (toolCalls.length === 0) return null;

  const resultMap = useMemo(() => new Map(toolResults.map((r) => [r.call_id, r])), [toolResults]);
  const allDone = toolCalls.every((tc) => resultMap.has(tc.call_id));

  return (
    <div
      className={`${className} overflow-hidden transition-colors`}
      style={{ border: '1px solid rgba(77,108,248,0.08)', boxShadow: '0 1px 4px rgba(77,108,248,0.04)', borderRadius: '0.75rem' }}
      aria-label="工具调用详情"
    >
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-3 px-3 py-2.5 hover:bg-zinc-800/30 transition-colors text-xs text-zinc-400"
      >
        {expanded ? <ChevronDown className="w-3.5 h-3.5 shrink-0" /> : <ChevronRight className="w-3.5 h-3.5 shrink-0" />}
        <Wrench className="w-3.5 h-3.5 shrink-0 text-zinc-500" />
        <span className="text-zinc-300">
          {allDone ? `调用了 ${toolCalls.length} 个工具` : `正在调用工具...`}
        </span>
        {!allDone && <Loader2 className="w-3 h-3 text-indigo-400 animate-spin shrink-0" />}
      </button>

      {expanded && (
        <div className="border-t border-zinc-800/50">
          {toolCalls.map((tc, idx) => {
            const result = resultMap.get(tc.call_id);
            const done = !!result;
            return (
              <div
                key={tc.call_id}
                className={`flex items-start gap-3 px-3 py-2 text-xs ${idx < toolCalls.length - 1 ? 'border-b border-zinc-800/30' : ''}`}
              >
                <div className="mt-0.5 shrink-0">
                  {done ? (
                    <div className="w-4 h-4 rounded-full bg-emerald-500/15 flex items-center justify-center">
                      <Check className="w-2.5 h-2.5 text-emerald-400" />
                    </div>
                  ) : (
                    <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <span className={`font-medium ${done ? 'text-zinc-300' : 'text-indigo-300'}`}>{tc.tool}</span>
                  {done && result!.output && (
                    <div className="mt-1 text-zinc-500 break-all leading-relaxed">
                      {result!.output.slice(0, 200)}
                      {result!.output.length > 200 && <span className="text-zinc-600"> ...({result!.output.length} 字符)</span>}
                    </div>
                  )}
                  {!done && <span className="text-zinc-500 ml-2">执行中</span>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
