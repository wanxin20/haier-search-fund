import { useEffect, useRef, useCallback } from 'react';
import { CheckCircle2, XCircle, Loader2, Circle, Pause } from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';
import { ToolTrace } from '../../components/ToolTrace';
import { StepSummaryCard } from './StepSummaryCard';
import type { WorkflowStepStatus } from './types';

const STATUS_ICON: Record<WorkflowStepStatus['status'], React.ReactNode> = {
  pending: <Circle className="w-4 h-4 text-zinc-600" />,
  running: <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />,
  completed: <CheckCircle2 className="w-4 h-4 text-emerald-400" />,
  failed: <XCircle className="w-4 h-4 text-red-400" />,
  paused: <Pause className="w-4 h-4 text-amber-400" />,
};

const STATUS_BADGE_CLASS: Record<WorkflowStepStatus['status'], string> = {
  pending: 'text-zinc-600 border-zinc-800',
  running: 'text-indigo-400 border-indigo-500/30',
  completed: 'text-emerald-400 border-emerald-500/30',
  failed: 'text-red-400 border-red-500/30',
  paused: 'text-amber-400 border-amber-500/30',
};

interface WorkflowCanvasProps {
  steps: WorkflowStepStatus[];
}

export function WorkflowCanvas({ steps }: WorkflowCanvasProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const viewportRef = useRef<HTMLElement | null>(null);
  const isNearBottomRef = useRef(true);

  const getViewport = useCallback(() => {
    if (!viewportRef.current && scrollRef.current) {
      viewportRef.current = scrollRef.current.querySelector('[data-slot="scroll-area-viewport"]') as HTMLElement | null;
    }
    return viewportRef.current;
  }, []);

  // 监听滚动，判断是否在底部附近
  useEffect(() => {
    const el = getViewport();
    if (!el) return;
    const handler = () => {
      isNearBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 150;
    };
    el.addEventListener('scroll', handler, { passive: true });
    return () => el.removeEventListener('scroll', handler);
  }, [getViewport]);

  // 新内容时自动滚动到底部
  useEffect(() => {
    if (!isNearBottomRef.current) return;
    const el = getViewport();
    if (el) {
      requestAnimationFrame(() => {
        el.scrollTop = el.scrollHeight;
      });
    }
  }, [steps, getViewport]);

  const activeSteps = steps.filter(s => s.status !== 'pending');

  return (
    <ScrollArea className="flex-1" ref={scrollRef}>
      <div className="p-6 max-w-4xl mx-auto space-y-6">
        {/* 紧凑步骤指示器 */}
        <div className="flex items-center gap-1.5 flex-wrap">
          {steps.map((step, i) => (
            <div key={step.step_id} className="flex items-center">
              {i > 0 && <div className="w-3 h-px bg-zinc-800 mx-0.5" />}
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-medium border ${
                step.status === 'completed' ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400' :
                step.status === 'running' ? 'bg-indigo-500/10 border-indigo-500/30 text-indigo-400' :
                step.status === 'failed' ? 'bg-red-500/10 border-red-500/30 text-red-400' :
                'bg-zinc-900 border-zinc-800 text-zinc-600'
              }`}>
                {i + 1}
              </div>
            </div>
          ))}
        </div>

        {/* 空状态 */}
        {activeSteps.length === 0 && (
          <div className="h-[50vh] flex flex-col items-center justify-center text-zinc-600 border-2 border-dashed border-zinc-800 rounded-3xl">
            <div className="w-12 h-12 mb-4 opacity-20 text-zinc-600">📊</div>
            <p className="text-sm font-mono uppercase tracking-widest">启动工作流后查看分析结果</p>
          </div>
        )}

        {/* 步骤卡片区 */}
        {activeSteps.map((step) => (
          <div
            key={step.step_id}
            className="animate-in fade-in slide-in-from-bottom-4 duration-300 space-y-3"
          >
            {/* 步骤标题 */}
            <div className="flex items-center gap-2">
              {STATUS_ICON[step.status]}
              <span className="text-sm font-medium text-zinc-200">
                步骤 {step.step_index + 1}: {step.step_name}
              </span>
              <Badge variant="outline" className={`ml-auto text-[10px] ${STATUS_BADGE_CLASS[step.status]}`}>
                {step.status.toUpperCase()}
              </Badge>
            </div>

            {/* Artifact 卡片（如果有） */}
            {step.artifacts.length > 0 ? (
              step.artifacts.map((artifact, i) => (
                <div key={i} className="animate-in fade-in duration-200">
                  <ArtifactRenderer artifact={artifact} />
                </div>
              ))
            ) : step.result ? (
              /* 保底摘要卡 */
              <StepSummaryCard result={step.result} />
            ) : null}

            {/* Tool trace（可折叠） */}
            {step.toolCalls.length > 0 && (
              <ToolTrace
                toolCalls={step.toolCalls}
                toolResults={step.toolResults}
                className="ml-0"
              />
            )}
          </div>
        ))}
      </div>
    </ScrollArea>
  );
}
