import { useState } from 'react';
import { updateProjectStage } from '../lib/cloud-api';
import { useConfirm } from './ConfirmDialog';
import { useToast } from '../hooks/useToast';
import stages from '../../../shared/schemas/project_stages.json';

const ORDERED_STAGES = stages['x-stages'].ordered_stages;
const TRANSITIONS: Record<string, string[]> = stages['x-allowed-transitions'].transitions;

interface StagePipelineProps {
  currentStage: string;
  projectId: string;
  onStageChanged: () => Promise<void>;
}

export function StagePipeline({ currentStage, projectId, onStageChanged }: StagePipelineProps) {
  const confirm = useConfirm();
  const toast = useToast();
  const [loading, setLoading] = useState(false);

  const currentOrder = ORDERED_STAGES.find(s => s.code === currentStage)?.order ?? 0;
  const allowed = TRANSITIONS[currentStage] ?? [];

  const handleClick = async (targetCode: string) => {
    if (loading) return;

    const targetLabel = ORDERED_STAGES.find(s => s.code === targetCode)?.label ?? targetCode;
    const currentLabel = ORDERED_STAGES.find(s => s.code === currentStage)?.label ?? currentStage;

    const ok = await confirm({
      title: '阶段流转确认',
      description: `确认将项目从「${currentLabel}」推进到「${targetLabel}」？`,
      confirmLabel: '确认流转',
    });
    if (!ok) return;

    setLoading(true);
    try {
      await updateProjectStage(projectId, targetCode);
      await onStageChanged();
    } catch (e) {
      toast.show(`阶段流转失败: ${e instanceof Error ? e.message : String(e)}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex items-center gap-1 px-3 py-1.5 overflow-x-auto">
      {ORDERED_STAGES.map((stage, i) => {
        const isCurrent = stage.code === currentStage;
        const isPast = stage.order < currentOrder;
        const isAllowed = allowed.includes(stage.code);

        return (
          <div key={stage.code} className="flex items-center shrink-0">
            {i > 0 && (
              <div className={`w-4 h-px mx-0.5 ${
                isPast || isCurrent ? 'bg-zinc-600' : 'bg-zinc-800'
              }`} />
            )}
            <button
              disabled={!isAllowed || loading}
              onClick={() => isAllowed && handleClick(stage.code)}
              className={`
                px-2 py-0.5 rounded text-[11px] font-medium transition-all whitespace-nowrap
                ${isCurrent
                  ? 'text-white shadow-sm'
                  : isPast
                    ? 'text-zinc-400 opacity-60'
                    : isAllowed
                      ? 'text-zinc-300 hover:text-white cursor-pointer hover:opacity-90'
                      : 'text-zinc-600 cursor-not-allowed'
                }
              `}
              style={
                isCurrent
                  ? { backgroundColor: stage.color }
                  : isPast
                    ? { backgroundColor: stage.color, opacity: 0.3 }
                    : undefined
              }
              title={isCurrent ? '当前阶段' : isAllowed ? `点击推进到「${stage.label}」` : stage.label}
            >
              {stage.label}
            </button>
          </div>
        );
      })}
    </div>
  );
}
