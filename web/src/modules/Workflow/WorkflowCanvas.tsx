import { useEffect, useRef, useCallback, useState } from 'react';
import { CheckCircle2, XCircle, Loader2, Circle, Pause, Pencil } from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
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
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState('');
  const [saving, setSaving] = useState(false);

  const selectedStep = selectedIndex !== null ? steps[selectedIndex] : null;
  const selectedContent = selectedStep?.content ?? '';

  // 切换选中项或外部 content 变化时，重置草稿与编辑态
  useEffect(() => {
    setDraft(selectedContent);
    setEditing(false);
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

  const handleSave = async () => {
    if (selectedIndex === null || !onSaveStep) return;
    if (!draft.trim()) return;
    if (draft === selectedContent) { setEditing(false); return; }
    setSaving(true);
    try {
      await onSaveStep(selectedIndex, draft);
      setEditing(false);
    } catch { /* 父层已处理错误提示 */ }
    finally { setSaving(false); }
  };

  const handleCancel = () => {
    setDraft(selectedContent);
    setEditing(false);
  };

  const activeSteps = steps.filter(s => s.status !== 'pending');

  return (
    <ScrollArea className="flex-1" ref={scrollRef}>
      <div className="p-6 max-w-4xl mx-auto space-y-6">
        {/* 紧凑步骤指示器 — 序号可点击切换选中 */}
        <div className="flex items-center gap-1.5 flex-wrap">
          {steps.map((step, i) => {
            const isSelected = selectedIndex === i;
            return (
              <div key={step.step_id} className="flex items-center">
                {i > 0 && <div className="w-3 h-px bg-zinc-800 mx-0.5" />}
                <button
                  type="button"
                  onClick={() => handleIndexClick(i)}
                  title={step.content ? step.content.split('\n')[0].slice(0, 40) : `指令 ${i + 1}`}
                  className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-medium border transition-all cursor-pointer hover:scale-110 focus:outline-none ${
                    isSelected ? 'ring-2 ring-indigo-400 ring-offset-2 ring-offset-zinc-950 ' : ''
                  }${
                    step.status === 'completed' ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400' :
                    step.status === 'running' ? 'bg-indigo-500/10 border-indigo-500/30 text-indigo-400' :
                    step.status === 'failed' ? 'bg-red-500/10 border-red-500/30 text-red-400' :
                    'bg-zinc-900 border-zinc-800 text-zinc-600 hover:border-zinc-600'
                  }`}
                >
                  {i + 1}
                </button>
              </div>
            );
          })}
        </div>

        {/* 选中序号下方的可编辑指令面板：默认显示第 0 步；无背景色，仅一个中性边框 */}
        {selectedStep && (
          <div className="animate-in fade-in slide-in-from-top-2 duration-200 rounded-xl border border-zinc-700 p-4">
            <div className="flex items-center gap-2 mb-3">
              <div className="w-7 h-7 rounded-lg border border-zinc-700 flex items-center justify-center text-xs font-bold text-zinc-300 shrink-0">
                {(selectedIndex ?? 0) + 1}
              </div>
              <span className="text-sm font-medium text-zinc-200">指令内容</span>
              <Badge variant="outline" className={`ml-auto text-[10px] ${STATUS_BADGE_CLASS[selectedStep.status]}`}>
                {selectedStep.status.toUpperCase()}
              </Badge>
            </div>
            {editing ? (
              <>
                <textarea
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  rows={Math.min(12, Math.max(3, draft.split('\n').length))}
                  className="w-full rounded-lg bg-zinc-950 border border-zinc-700 text-sm text-zinc-100 p-3 resize-y focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  autoFocus
                />
                <div className="flex justify-end gap-2 mt-2">
                  <Button variant="ghost" size="sm" onClick={handleCancel} disabled={saving} className="text-xs text-zinc-400 hover:text-zinc-200">
                    取消
                  </Button>
                  <Button size="sm" onClick={handleSave} disabled={saving || !draft.trim()} className="text-xs bg-indigo-600 hover:bg-indigo-700">
                    {saving ? <><Loader2 className="w-3 h-3 mr-1 animate-spin" /> 保存中...</> : '保存'}
                  </Button>
                </div>
              </>
            ) : (
              <>
                <div className="text-sm text-zinc-200 whitespace-pre-wrap break-words min-h-[1.5rem]">
                  {selectedContent || <span className="text-zinc-500 italic">（空指令）</span>}
                </div>
                {canEdit && onSaveStep && (
                  <div className="flex justify-end mt-3">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setEditing(true)}
                      disabled={editDisabled}
                      className="text-xs text-zinc-500 hover:text-indigo-400 h-7"
                    >
                      <Pencil className="w-3 h-3 mr-1" /> 编辑
                    </Button>
                  </div>
                )}
              </>
            )}
          </div>
        )}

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
