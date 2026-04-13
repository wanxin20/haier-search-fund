import { useState, useEffect, useCallback } from 'react';
import { Play, GitMerge, ArrowRight, TrendingUp, Bot, LayoutDashboard, Loader2, XCircle } from 'lucide-react';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { getCloudWorkflows, getCloudWorkflow } from '../../lib/cloud-api';
import type { CloudWorkflow, CloudWorkflowDetail } from '../../lib/cloud-api';
import { useProjectContext } from '../../contexts/ProjectContext';
import type { WorkflowDefinition } from './types';

/** 云端详情 → 前端 WorkflowDefinition 映射 */
function toWorkflowDefinition(detail: CloudWorkflowDetail): WorkflowDefinition {
  return {
    id: detail.id,
    name: detail.name,
    description: detail.description ?? '',
    category: detail.trigger_type === 'manual' ? '手动触发' : detail.trigger_type,
    steps: (detail.steps ?? []).map((s, i) => ({
      id: s.id ?? `step_${i}`,
      name: s.name,
      type: (s.action === 'human_review' ? 'human_review' : s.action === 'tool' ? 'tool' : 'agent') as 'agent' | 'tool' | 'human_review',
      config: s.params ?? {},
      system_prompt: s.system_prompt,
      model: s.model,
      tools: s.tools,
      mcp_servers: s.mcp_servers,
      skills: s.skills,
      max_turns: s.max_turns,
    })),
  };
}

export function WorkflowList({ onSelect, searchQuery }: { onSelect: (wf: WorkflowDefinition) => void; searchQuery: string }) {
  const [workflows, setWorkflows] = useState<CloudWorkflow[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { activeProject } = useProjectContext();

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getCloudWorkflows(activeProject?.id)
      .then((list) => { if (!cancelled) setWorkflows(list); })
      .catch((e) => { if (!cancelled) setError(e.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [activeProject?.id]);

  const handleSelect = useCallback(async (wf: CloudWorkflow) => {
    setLoadingDetail(true);
    try {
      const detail = await getCloudWorkflow(wf.id);
      onSelect(toWorkflowDefinition(detail));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载工作流详情失败');
    } finally {
      setLoadingDetail(false);
    }
  }, [onSelect]);

  const filtered = searchQuery
    ? workflows.filter((wf) => {
        const q = searchQuery.toLowerCase();
        return wf.name.toLowerCase().includes(q) || (wf.description ?? '').toLowerCase().includes(q);
      })
    : workflows;

  return (
    <ScrollArea className="h-full">
      {loadingDetail && (
        <div className="absolute inset-0 z-10 bg-zinc-950/60 flex items-center justify-center">
          <Loader2 className="w-6 h-6 text-indigo-400 animate-spin" />
        </div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 pb-20 p-8">
        {filtered.map((wf) => (
          <div
            key={wf.id}
            onClick={() => handleSelect(wf)}
            className="group rounded-xl border border-zinc-800 bg-zinc-900/50 hover:bg-zinc-900 hover:border-indigo-500/50 transition-all cursor-pointer overflow-hidden flex flex-col h-[220px]"
          >
            <div className="p-5 flex-1 flex flex-col">
              <div className="flex justify-between items-start mb-4">
                <div className="w-10 h-10 rounded-lg bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center">
                  <GitMerge className="w-5 h-5 text-indigo-400" />
                </div>
                <div className="flex items-center gap-2">
                  {wf.run_count > 0 && (
                    <Badge variant="outline" className="bg-zinc-950 border-zinc-800 text-zinc-500 text-[10px]">
                      已运行 {wf.run_count} 次
                    </Badge>
                  )}
                  <Badge variant="outline" className={`text-[10px] ${
                    wf.status === 'active' ? 'text-emerald-400 border-emerald-500/30' :
                    wf.status === 'draft' ? 'text-zinc-500 border-zinc-700' :
                    'text-zinc-500 border-zinc-700'
                  }`}>
                    {wf.status === 'active' ? '已发布' : wf.status === 'draft' ? '草稿' : wf.status}
                  </Badge>
                </div>
              </div>
              <h3 className="text-lg font-semibold text-zinc-100 mb-2 group-hover:text-indigo-400 transition-colors">{wf.name}</h3>
              <p className="text-sm text-zinc-400 line-clamp-2 mb-4 flex-1">{wf.description ?? '暂无描述'}</p>
            </div>
            <div className="h-12 border-t border-zinc-800 bg-zinc-900/80 px-5 flex items-center justify-between">
              <span className="text-zinc-500 text-xs font-mono">{wf.trigger_type}</span>
              <ArrowRight className="w-4 h-4 text-zinc-500 group-hover:text-indigo-500 transition-colors" />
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
            <p className="text-sm text-zinc-600 mt-2">请在管理后台创建工作流</p>
          </div>
        )}
      </div>
    </ScrollArea>
  );
}

export function WorkflowDetail({ workflow, onRun }: { workflow: WorkflowDefinition | null; onRun: () => void }) {
  if (!workflow) {
    return (
      <div className="flex flex-col h-full items-center justify-center text-zinc-500">
        <GitMerge className="w-10 h-10 mb-3 text-zinc-700" />
        <p>未选择工作流</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <div className="p-8 border-b border-zinc-800 bg-zinc-900/30 shrink-0">
        <div className="max-w-4xl mx-auto flex items-start justify-between">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Badge className="bg-indigo-500/20 text-indigo-400 border-indigo-500/50">{workflow.category}</Badge>
            </div>
            <h2 className="text-3xl font-bold text-zinc-100 mb-2">{workflow.name}</h2>
            <p className="text-zinc-400 max-w-2xl">{workflow.description}</p>
          </div>
          <Button onClick={onRun} size="lg" className="bg-indigo-600 hover:bg-indigo-700 text-white shadow-[0_0_20px_rgba(79,70,229,0.3)]">
            <Play className="w-5 h-5 mr-2" />
            进入工作流界面
          </Button>
        </div>
      </div>

      <ScrollArea className="flex-1 bg-zinc-950">
        <div className="max-w-4xl mx-auto p-8">
          <div className="grid grid-cols-2 gap-12">
            <div>
              <h3 className="text-lg font-semibold text-zinc-200 mb-6">工作流编排 (Orchestration)</h3>
              <div className="space-y-4">
                {workflow.steps.map((step, i) => (
                  <div key={step.id} className="flex items-center gap-4 p-3 rounded-xl border border-zinc-800 bg-zinc-900/20">
                    <div className="w-8 h-8 rounded-lg bg-zinc-800 flex items-center justify-center text-xs font-bold text-zinc-500">
                      {i + 1}
                    </div>
                    <div className="flex-1">
                      <div className="text-sm font-medium text-zinc-200">{step.name}</div>
                      <div className="text-[10px] font-mono text-zinc-500">{step.id}</div>
                    </div>
                    <Badge
                      variant="outline"
                      className={
                        step.type === 'human_review'
                          ? 'text-amber-400 border-amber-500/20'
                          : step.type === 'tool'
                          ? 'text-emerald-400 border-emerald-500/20'
                          : 'text-indigo-400 border-indigo-500/20'
                      }
                    >
                      {step.type.toUpperCase().replace('_', ' ')}
                    </Badge>
                  </div>
                ))}
              </div>
            </div>
            <div className="space-y-8">
              <div>
                <h3 className="text-lg font-semibold text-zinc-200 mb-4">交互模式</h3>
                <div className="p-4 rounded-2xl border border-zinc-800 bg-zinc-900/50 space-y-4">
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-lg bg-indigo-500/10 flex items-center justify-center shrink-0">
                      <Bot className="w-4 h-4 text-indigo-400" />
                    </div>
                    <div>
                      <div className="text-sm font-medium text-zinc-200">左侧：节点配置 + 调优面板</div>
                      <div className="text-xs text-zinc-500 mt-1">点击节点查看/修改配置，单独重跑调优。</div>
                    </div>
                  </div>
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-lg bg-emerald-500/10 flex items-center justify-center shrink-0">
                      <LayoutDashboard className="w-4 h-4 text-emerald-400" />
                    </div>
                    <div>
                      <div className="text-sm font-medium text-zinc-200">右侧：流式渲染看板</div>
                      <div className="text-xs text-zinc-500 mt-1">实时展示每个节点的分析结果和工具调用。</div>
                    </div>
                  </div>
                </div>
              </div>
              <div className="p-6 rounded-2xl border border-amber-500/20 bg-amber-500/5">
                <div className="flex items-center gap-2 mb-2 text-amber-400">
                  <TrendingUp className="w-4 h-4" />
                  <span className="text-sm font-bold uppercase tracking-wider">核心价值</span>
                </div>
                <p className="text-xs text-zinc-400 leading-relaxed">
                  每个节点独立调优，快速迭代 prompt — 改配置 → 一键重跑 → 看结果。
                  上游输出自动缓存，重跑不需要从头来。
                </p>
              </div>
            </div>
          </div>
        </div>
      </ScrollArea>
    </div>
  );
}
