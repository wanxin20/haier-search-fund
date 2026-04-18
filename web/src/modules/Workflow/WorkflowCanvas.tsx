import { useEffect, useRef, useCallback, useState } from 'react';
import { CheckCircle2, XCircle, Loader2, Circle, Pause } from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs';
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

const STATUS_BUTTON_CLASS: Record<WorkflowStepStatus['status'], string> = {
  pending: 'bg-zinc-900 border-zinc-800 text-zinc-600',
  running: 'bg-indigo-500/10 border-indigo-500/30 text-indigo-400',
  completed: 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400',
  failed: 'bg-red-500/10 border-red-500/30 text-red-400',
  paused: 'bg-amber-500/10 border-amber-500/30 text-amber-400',
};

type DashboardTab = 'process' | 'output';

const isTerminalStatus = (status: WorkflowStepStatus['status']): boolean =>
  status === 'completed' || status === 'failed' || status === 'paused';

// 未显式选择过 tab 时的默认视图：终态直接看输出，否则看运行过程
const defaultDashboardTab = (status: WorkflowStepStatus['status']): DashboardTab =>
  isTerminalStatus(status) ? 'output' : 'process';

// 流式文本展示样式：过程页与输出页的降级文本共用
const STREAM_TEXT_CLASS =
  'rounded-lg border border-zinc-800 bg-zinc-900/30 p-4 text-sm text-zinc-300 leading-relaxed whitespace-pre-wrap break-words';
const EMPTY_PLACEHOLDER_CLASS = 'text-xs text-zinc-600 py-8 text-center';

interface WorkflowCanvasProps {
  steps: WorkflowStepStatus[];
  /** 是否允许编辑指令（权限） */
  canEdit?: boolean;
  /** 禁用编辑（如运行中） */
  editDisabled?: boolean;
  /** 保存指令内容的回调 */
  onSaveStep?: (index: number, content: string) => Promise<void>;
}

export function WorkflowCanvas({ steps, canEdit, editDisabled, onSaveStep }: WorkflowCanvasProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const viewportRef = useRef<HTMLElement | null>(null);
  const isNearBottomRef = useRef(true);

  // 默认选中第 0 步，让指令内容在看板加载时就展示；点击切换按钮切到其他步骤
  const [selectedIndex, setSelectedIndex] = useState<number | null>(
    () => (steps.length > 0 ? 0 : null),
  );
  // 指令框即编辑框：无独立"编辑态"，draft 始终反映当前可见内容，失焦时静默保存
  const [draft, setDraft] = useState('');
  const [saving, setSaving] = useState(false);
  // 每步独立记忆 tab 选择；无记录时按 status 取默认（不做自动切换，尊重用户显式选择）
  const [tabByStep, setTabByStep] = useState<Record<string, DashboardTab>>({});

  const selectedStep = selectedIndex !== null ? steps[selectedIndex] : null;
  const selectedContent = selectedStep?.content ?? '';

  useEffect(() => {
    setDraft(selectedContent);
  }, [selectedIndex, selectedContent]);

  // 步骤数变化：为空清零；有步骤但未选或越界时回退到第 0 步，保持"默认显示"
  useEffect(() => {
    if (steps.length === 0) {
      if (selectedIndex !== null) setSelectedIndex(null);
    } else if (selectedIndex === null || selectedIndex >= steps.length) {
      setSelectedIndex(0);
    }
  }, [steps.length, selectedIndex]);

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

  // 切换按钮：点击对应序号切到该步骤；点同一个不再收起，保持内容常驻
  const handleIndexClick = (i: number) => {
    setSelectedIndex(i);
  };

  const canSaveEdit = !!canEdit && !!onSaveStep && !editDisabled;

  // 失焦时静默保存：空 → 回滚；无变更 → 跳过；失败 → 回滚草稿到旧内容
  const handleBlur = async () => {
    if (!canSaveEdit || selectedIndex === null || !onSaveStep) return;
    if (!draft.trim()) { setDraft(selectedContent); return; }
    if (draft === selectedContent) return;
    setSaving(true);
    try {
      await onSaveStep(selectedIndex, draft);
    } catch {
      setDraft(selectedContent);
    } finally {
      setSaving(false);
    }
  };

  const dashboardStep = selectedStep && selectedStep.status !== 'pending' ? selectedStep : null;
  const dashboardTab: DashboardTab | null = dashboardStep
    ? (tabByStep[dashboardStep.step_id] ?? defaultDashboardTab(dashboardStep.status))
    : null;

  const handleTabClick = (tab: DashboardTab) => {
    if (!dashboardStep) return;
    setTabByStep(prev => ({ ...prev, [dashboardStep.step_id]: tab }));
  };

  return (
    <ScrollArea className="flex-1" ref={scrollRef}>
      <div className="p-6 max-w-4xl mx-auto space-y-6">
        {/* 步骤序号开关：任意步骤都可点击切换；pending 仅视觉淡化，进入后允许查看/编辑指令 */}
        <div className="flex items-center gap-1.5 flex-wrap">
          {steps.map((step, i) => {
            const isSelected = selectedIndex === i;
            const isPending = step.status === 'pending';
            return (
              <div key={step.step_id} className="flex items-center">
                {i > 0 && <div className="w-3 h-px bg-zinc-800 mx-0.5" />}
                <button
                  type="button"
                  onClick={() => handleIndexClick(i)}
                  title={step.content?.split('\n')[0].slice(0, 40) || `指令 ${i + 1}`}
                  className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-medium border transition-all focus:outline-none cursor-pointer hover:scale-110 ${
                    isPending ? 'opacity-50 hover:opacity-80' : ''
                  } ${
                    isSelected ? 'ring-2 ring-indigo-400 ring-offset-2 ring-offset-zinc-950 ' : ''
                  }${STATUS_BUTTON_CLASS[step.status]}`}
                >
                  {i + 1}
                </button>
              </div>
            );
          })}
        </div>

        {selectedStep && (
          <div className="animate-in fade-in slide-in-from-top-2 duration-200 space-y-2">
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg border border-zinc-700 flex items-center justify-center text-xs font-bold text-zinc-300 shrink-0">
                {(selectedIndex ?? 0) + 1}
              </div>
              <span className="text-sm font-medium text-zinc-200">指令内容</span>
              {saving && <Loader2 className="w-3.5 h-3.5 text-zinc-500 animate-spin" />}
            </div>
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onBlur={handleBlur}
              readOnly={!canSaveEdit || saving}
              placeholder={canSaveEdit ? '点击此处编辑指令内容' : ''}
              rows={3}
              className={`w-full rounded-xl bg-transparent border border-zinc-700 text-sm text-zinc-100 p-4 resize-none field-sizing-content whitespace-pre-wrap break-words focus:outline-none focus:ring-1 focus:ring-zinc-500 placeholder:text-zinc-600 ${!canSaveEdit ? 'cursor-default' : ''} ${saving ? 'opacity-60' : ''}`}
            />
          </div>
        )}

        {selectedStep && selectedStep.status === 'pending' && (
          <div className="h-[40vh] flex items-center justify-center text-zinc-600 border-2 border-dashed border-zinc-800 rounded-3xl">
            <span className="text-sm">还未执行</span>
          </div>
        )}

        {dashboardStep && dashboardTab && (
          <Tabs
            key={dashboardStep.step_id}
            value={dashboardTab}
            onValueChange={(v) => handleTabClick(v as DashboardTab)}
            className="animate-in fade-in duration-200"
          >
            <div className="flex items-center gap-2 flex-wrap">
              {STATUS_ICON[dashboardStep.status]}
              <span className="text-sm font-medium text-zinc-200">
                步骤 {dashboardStep.step_index + 1}
              </span>
              <Badge variant="outline" className={`text-[10px] ${STATUS_BADGE_CLASS[dashboardStep.status]}`}>
                {dashboardStep.status.toUpperCase()}
              </Badge>
              <TabsList className="ml-auto bg-zinc-900/50 border border-zinc-800 h-auto p-0.5">
                <TabsTrigger
                  value="process"
                  className="text-xs h-auto px-3 py-1 text-zinc-500 hover:text-zinc-300 data-active:bg-zinc-800 data-active:text-zinc-100 dark:data-active:bg-zinc-800 dark:data-active:text-zinc-100"
                >
                  过程
                </TabsTrigger>
                <TabsTrigger
                  value="output"
                  className="text-xs h-auto px-3 py-1 text-zinc-500 hover:text-zinc-300 data-active:bg-zinc-800 data-active:text-zinc-100 dark:data-active:bg-zinc-800 dark:data-active:text-zinc-100"
                >
                  输出
                </TabsTrigger>
              </TabsList>
            </div>

            <TabsContent value="process" className="space-y-3 flex-none mt-0">
              {dashboardStep.result ? (
                <div className={STREAM_TEXT_CLASS}>{dashboardStep.result}</div>
              ) : dashboardStep.toolCalls.length === 0 ? (
                <div className={EMPTY_PLACEHOLDER_CLASS}>等待模型输出…</div>
              ) : null}
              {dashboardStep.toolCalls.length > 0 && (
                <ToolTrace
                  toolCalls={dashboardStep.toolCalls}
                  toolResults={dashboardStep.toolResults}
                />
              )}
            </TabsContent>

            <TabsContent value="output" className="space-y-3 flex-none mt-0">
              {dashboardStep.artifacts.length > 0 ? (
                dashboardStep.artifacts.map((artifact, i) => (
                  <div key={i} className="animate-in fade-in duration-200">
                    <ArtifactRenderer artifact={artifact} />
                  </div>
                ))
              ) : dashboardStep.result ? (
                // 流式期间用纯文本，终态才渲染 markdown，避免 react-markdown 每个 chunk 重新解析
                isTerminalStatus(dashboardStep.status) ? (
                  <StepSummaryCard result={dashboardStep.result} />
                ) : (
                  <div className={STREAM_TEXT_CLASS}>{dashboardStep.result}</div>
                )
              ) : (
                <div className={EMPTY_PLACEHOLDER_CLASS}>暂无输出</div>
              )}
            </TabsContent>
          </Tabs>
        )}
      </div>
    </ScrollArea>
  );
}
