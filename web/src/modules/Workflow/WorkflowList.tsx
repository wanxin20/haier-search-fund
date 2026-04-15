import { useState, useEffect, useCallback } from 'react';
import { Play, GitMerge, ArrowRight, Loader2, XCircle, Wand2, Clock, Trash2, User as UserIcon } from 'lucide-react';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { getCloudWorkflows, getCloudWorkflow, deleteCloudWorkflow, updateCloudWorkflow } from '../../lib/cloud-api';
import type { CloudWorkflow, CloudWorkflowDetail } from '../../lib/cloud-api';
import { useAuthContext } from '../../contexts/AuthContext';
import { EditableStepCard } from './EditableStepCard';

export function WorkflowList({
  onSelect, searchQuery,
}: {
  onSelect: (detail: CloudWorkflowDetail) => void;
  searchQuery: string;
}) {
  const [workflows, setWorkflows] = useState<CloudWorkflow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadWorkflows = useCallback(() => {
    setLoading(true);
    setError(null);
    getCloudWorkflows()
      .then(setWorkflows)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { loadWorkflows(); }, [loadWorkflows]);

  const handleSelect = useCallback(async (wf: CloudWorkflow) => {
    try {
      const detail = await getCloudWorkflow(wf.id);
      onSelect(detail);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载工作流详情失败');
    }
  }, [onSelect]);

  const handleDelete = useCallback(async (e: React.MouseEvent, wf: CloudWorkflow) => {
    e.stopPropagation();
    if (!window.confirm(`确定删除工作流「${wf.name}」？`)) return;
    try {
      await deleteCloudWorkflow(wf.id);
      loadWorkflows();
    } catch (err) {
      setError(err instanceof Error ? err.message : '删除失败');
    }
  }, [loadWorkflows]);

  const filtered = searchQuery
    ? workflows.filter(wf => {
        const q = searchQuery.toLowerCase();
        return wf.name.toLowerCase().includes(q) || (wf.description ?? '').toLowerCase().includes(q);
      })
    : workflows;

  return (
    <ScrollArea className="h-full">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 pb-20 p-8">
        {filtered.map(wf => (
          <div
            key={wf.id}
            onClick={() => handleSelect(wf)}
            className="group rounded-xl border border-zinc-800 bg-zinc-900/50 hover:bg-zinc-900 hover:border-indigo-500/50 transition-all cursor-pointer overflow-hidden flex flex-col h-[220px] relative"
          >
            <Button
              variant="ghost"
              size="sm"
              onClick={(e) => handleDelete(e, wf)}
              className="absolute top-2 right-2 h-7 w-7 p-0 text-zinc-600 hover:text-red-400 opacity-0 group-hover:opacity-100 z-10"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </Button>
            <div className="p-5 flex-1 flex flex-col">
              <div className="flex justify-between items-start mb-4">
                <div className="w-10 h-10 rounded-lg bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center">
                  <GitMerge className="w-5 h-5 text-indigo-400" />
                </div>
                <div className="flex items-center gap-2 mr-8">
                  {wf.run_count > 0 && (
                    <Badge variant="outline" className="bg-zinc-900 border-zinc-800 text-zinc-500 text-[10px]">
                      已运行 {wf.run_count} 次
                    </Badge>
                  )}
                </div>
              </div>
              <h3 className="text-lg font-semibold text-zinc-100 mb-2 group-hover:text-indigo-400 transition-colors">{wf.name}</h3>
              <p className="text-sm text-zinc-400 line-clamp-2 mb-4 flex-1">{wf.description ?? '暂无描述'}</p>
            </div>
            <div className="h-12 border-t border-zinc-800 bg-zinc-900/80 px-5 flex items-center justify-between">
              <div className="flex items-center gap-3 text-zinc-500 text-xs min-w-0">
                <div className="flex items-center gap-1.5 shrink-0">
                  {wf.source_session_id ? (
                    <><Wand2 className="w-3 h-3 text-indigo-400" /> 对话录制</>
                  ) : (
                    <><Clock className="w-3 h-3" /> 手动创建</>
                  )}
                </div>
                {wf.user_name && (
                  <div className="flex items-center gap-1 text-zinc-600 truncate">
                    <UserIcon className="w-3 h-3 shrink-0" />
                    <span className="truncate" title={wf.user_name}>{wf.user_name}</span>
                  </div>
                )}
              </div>
              <ArrowRight className="w-4 h-4 text-zinc-500 group-hover:text-indigo-500 transition-colors shrink-0" />
            </div>
          </div>
        ))}

        {loading && (
          <div className="col-span-full text-center py-16 text-zinc-500">
            <Loader2 className="w-8 h-8 mx-auto mb-4 text-indigo-400 animate-spin" />
            <p className="text-sm">加载工作流...</p>
          </div>
        )}

        {error && (
          <div className="col-span-full text-center py-16 text-red-400">
            <XCircle className="w-8 h-8 mx-auto mb-4" />
            <p className="text-sm">加载失败: {error}</p>
          </div>
        )}

        {!loading && !error && workflows.length === 0 && (
          <div className="col-span-full text-center py-16 text-zinc-500">
            <GitMerge className="w-12 h-12 mx-auto mb-4 text-zinc-700" />
            <p className="text-lg">暂无工作流</p>
            <p className="text-sm text-zinc-600 mt-2">在对话页面点击「录制为工作流」按钮保存当前对话</p>
          </div>
        )}
      </div>
    </ScrollArea>
  );
}

export function WorkflowDetail({
  workflow, onRun, onWorkflowUpdate,
}: {
  workflow: CloudWorkflowDetail | null;
  onRun: () => void;
  /** 步骤保存成功后通知父层刷新 selected */
  onWorkflowUpdate?: (updated: CloudWorkflowDetail) => void;
}) {
  const { user } = useAuthContext();
  // 仅创建者或管理员可编辑（后端同权限，避免普通用户点了再 403）
  const canEdit = !!workflow && !!user && (
    workflow.user_id === user.id || user.role === 'admin' || user.role === 'super_admin'
  );

  if (!workflow) {
    return (
      <div className="flex flex-col h-full items-center justify-center text-zinc-500">
        <GitMerge className="w-10 h-10 mb-3 text-zinc-700" />
        <p>未选择工作流</p>
      </div>
    );
  }

  const steps = workflow.steps ?? [];

  const handleSaveStep = async (index: number, newContent: string) => {
    const newSteps = steps.map((s, j) => j === index ? { ...s, content: newContent } : s);
    await updateCloudWorkflow(workflow.id, { steps: newSteps });
    onWorkflowUpdate?.({ ...workflow, steps: newSteps });
  };

  return (
    <div className="flex flex-col h-full">
      <div className="p-8 border-b border-zinc-800 bg-zinc-900/30 shrink-0">
        <div className="max-w-4xl mx-auto flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-2">
              {workflow.source_session_id ? (
                <Badge className="bg-indigo-500/20 text-indigo-400 border-indigo-500/50 text-[10px]">
                  <Wand2 className="w-3 h-3 mr-1" /> 对话录制
                </Badge>
              ) : (
                <Badge className="bg-zinc-800 text-zinc-400 border-zinc-700 text-[10px]">手动创建</Badge>
              )}
              <Badge variant="outline" className="text-zinc-500 border-zinc-700 text-[10px]">
                {steps.length} 条指令
              </Badge>
              {workflow.run_count > 0 && (
                <Badge variant="outline" className="text-zinc-500 border-zinc-700 text-[10px]">
                  已运行 {workflow.run_count} 次
                </Badge>
              )}
              {workflow.user_name && (
                <Badge variant="outline" className="text-zinc-500 border-zinc-700 text-[10px]">
                  <UserIcon className="w-3 h-3 mr-1" /> {workflow.user_name}
                </Badge>
              )}
            </div>
            <h2 className="text-3xl font-bold text-zinc-100 mb-2">{workflow.name}</h2>
            <p className="text-zinc-400 max-w-2xl">{workflow.description ?? '—'}</p>
          </div>
          <Button onClick={onRun} size="lg" className="bg-indigo-600 hover:bg-indigo-700 text-white shadow-[0_0_20px_rgba(79,70,229,0.3)] shrink-0 ml-4">
            <Play className="w-5 h-5 mr-2" /> 运行工作流
          </Button>
        </div>
      </div>

      <ScrollArea className="flex-1 bg-zinc-950">
        <div className="max-w-4xl mx-auto p-8">
          <h3 className="text-lg font-semibold text-zinc-200 mb-6">指令序列</h3>
          <div className="space-y-3">
            {steps.map((step, i) => (
              <EditableStepCard
                key={step.id ?? i}
                index={i}
                content={step.content}
                canEdit={canEdit}
                onSave={(newContent) => handleSaveStep(i, newContent)}
                rightBadge={step.requires_attachment ? (
                  <Badge className="bg-amber-500/10 text-amber-400 border border-amber-500/30 text-[10px] shrink-0">
                    需要附件
                  </Badge>
                ) : undefined}
              >
                {step.note && (
                  <div className="text-xs text-zinc-500 mt-2 italic">{step.note}</div>
                )}
              </EditableStepCard>
            ))}
          </div>
        </div>
      </ScrollArea>
    </div>
  );
}
