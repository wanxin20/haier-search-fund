import { useState, useMemo } from 'react';
import { Check, ChevronRight, ChevronDown, Loader2, Wrench, Ban } from 'lucide-react';
import type { ToolCallEvent, ToolResultEvent } from '../hooks/useAgent';

interface ToolTraceProps {
  toolCalls: ToolCallEvent[];
  toolResults: ToolResultEvent[];
  /** 外层额外类名 */
  className?: string;
  /** 当前消息是否仍在流式输出中。为 false 时，未收到 result 的工具视为已中断（用户 Stop 或连接异常）。 */
  isStreaming?: boolean;
}

export function ToolTrace({ toolCalls, toolResults, className = '', isStreaming = false }: ToolTraceProps) {
  const [expanded, setExpanded] = useState(false);
  if (toolCalls.length === 0) return null;

  const resultMap = useMemo(() => new Map(toolResults.map((r) => [r.call_id, r])), [toolResults]);
  const doneCount = toolCalls.reduce((n, tc) => n + (resultMap.has(tc.call_id) ? 1 : 0), 0);
  const allDone = doneCount === toolCalls.length;
  // 未完成但已不在流式中 —— 说明用户主动停止或流异常中断，剩余工具不会再收到 result
  const interrupted = !allDone && !isStreaming;

  const headerText = allDone
    ? `调用了 ${toolCalls.length} 个工具`
    : interrupted
      ? `已中断（${doneCount}/${toolCalls.length}）`
      : `正在调用工具...`;

  return (
    <div
      className={`${className} overflow-hidden transition-colors glass-card`}
      aria-label="工具调用详情"
    >
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-3 px-3 py-2.5 hover:bg-zinc-800/30 transition-colors text-xs text-zinc-400"
      >
        {expanded ? <ChevronDown className="w-3.5 h-3.5 shrink-0" /> : <ChevronRight className="w-3.5 h-3.5 shrink-0" />}
        <Wrench className="w-3.5 h-3.5 shrink-0 text-zinc-500" />
        <span className={interrupted ? 'text-zinc-500' : 'text-zinc-300'}>{headerText}</span>
        {!allDone && isStreaming && <Loader2 className="w-3 h-3 text-indigo-400 animate-spin shrink-0" />}
        {interrupted && <Ban className="w-3 h-3 text-zinc-500 shrink-0" />}
      </button>

      {expanded && (
        <div className="border-t border-zinc-800/50">
          {toolCalls.map((tc, idx) => {
            const result = resultMap.get(tc.call_id);
            const done = !!result;
            const aborted = !done && interrupted;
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
                  ) : aborted ? (
                    <div className="w-4 h-4 rounded-full bg-zinc-500/15 flex items-center justify-center">
                      <Ban className="w-2.5 h-2.5 text-zinc-400" />
                    </div>
                  ) : (
                    <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <span className={`font-medium ${done ? 'text-zinc-300' : aborted ? 'text-zinc-500' : 'text-indigo-300'}`}>{tc.tool}</span>
                  {done && result!.output && (
                    <div className="mt-1 text-zinc-500 break-all leading-relaxed">
                      {result!.output.slice(0, 200)}
                      {result!.output.length > 200 && <span className="text-zinc-600"> ...({result!.output.length} 字符)</span>}
                    </div>
                  )}
                  {!done && !aborted && <span className="text-zinc-500 ml-2">执行中</span>}
                  {aborted && <span className="text-zinc-500 ml-2">已中断</span>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
