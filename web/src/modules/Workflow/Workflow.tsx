import { useState, useRef, useCallback, useMemo, useEffect } from 'react';
import {
  Search, GitMerge, Bot, Send, LayoutDashboard, Download,
  Square, Loader2, CheckCircle2, XCircle, Circle,
} from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { replayWorkflow } from '../../lib/api';
import { updateCloudWorkflow } from '../../lib/cloud-api';
import { WorkflowCanvas } from './WorkflowCanvas';
import { useElementAutoScroll } from '../../hooks/useAutoScroll';
import { readSSEStream } from '../../lib/sse';
import { extractVariables } from '../../lib/workflow-variables';
import type { InstructionRunState } from './types';
import { WorkflowList, WorkflowDetail } from './WorkflowList';
import { EditableStepCard } from './EditableStepCard';
import type { CloudWorkflowDetail } from '../../lib/cloud-api';
import { useProjectContext } from '../../contexts/ProjectContext';
import { useAuthContext } from '../../contexts/AuthContext';

export function Workflow() {
  const [view, setView] = useState<'list' | 'detail' | 'execution'>('list');
  const [selected, setSelected] = useState<CloudWorkflowDetail | null>(null);
  const [wfSearch, setWfSearch] = useState('');

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 overflow-hidden">
      <div className="h-16 border-b border-zinc-800 flex items-center justify-between px-8 shrink-0 bg-zinc-900/50">
        <div className="flex items-center gap-4">
          <h1 className="text-xl font-semibold text-zinc-100 flex items-center gap-2">
            <GitMerge className="w-5 h-5 text-indigo-400" />
            工作流中心
          </h1>
          {view !== 'list' && (
            <>
              <div className="h-6 w-px bg-zinc-800 mx-2"></div>
              <Button variant="ghost" onClick={() => setView('list')} className="text-zinc-400 hover:text-zinc-100">
                &larr; 返回列表
              </Button>
            </>
          )}
        </div>

        {view === 'list' && (
          <div className="relative w-64">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-zinc-400" />
            <Input
              placeholder="搜索工作流..."
              value={wfSearch}
              onChange={(e) => setWfSearch(e.target.value)}
              className="pl-9 bg-zinc-900 border-zinc-800 h-9"
            />
          </div>
        )}
      </div>

      <div className="flex-1 overflow-hidden relative">
        {view === 'list' && (
          <WorkflowList
            searchQuery={wfSearch}
            onSelect={(wf) => { setSelected(wf); setView('detail'); }}
          />
        )}
        {view === 'detail' && <WorkflowDetail workflow={selected} onRun={() => setView('execution')} onWorkflowUpdate={setSelected} />}
        {view === 'execution' && selected && (
          <WorkflowExecutionView workflow={selected} onWorkflowUpdate={setSelected} />
        )}
      </div>
    </div>
  );
}

const STATUS_ICON: Record<InstructionRunState['status'], React.ReactNode> = {
  pending: <Circle className="w-3.5 h-3.5 text-zinc-600" />,
  running: <Loader2 className="w-3.5 h-3.5 text-indigo-400 animate-spin" />,
  completed: <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />,
  failed: <XCircle className="w-3.5 h-3.5 text-red-400" />,
};

function WorkflowExecutionView({ workflow, onWorkflowUpdate }: {
  workflow: CloudWorkflowDetail;
  onWorkflowUpdate?: (updated: CloudWorkflowDetail) => void;
}) {
  const { activeProject } = useProjectContext();
  const { user } = useAuthContext();
  const steps = useMemo(() => workflow.steps ?? [], [workflow.steps]);
  const canEdit = !!user && (
    workflow.user_id === user.id || user.role === 'admin' || user.role === 'super_admin'
  );

  // 变量合并策略：以指令内容中实际出现的 {{key}} 为准（权威），
  // 用 workflow.variables 中的 question/default 作为元信息补充；
  // 缺元信息的变量回退到 key 作 label、空默认值
  const variableSpecs = useMemo(() => {
    const keys = extractVariables(steps);
    const metaMap = new Map(
      (workflow.variables ?? []).map(v => [v.key, v]),
    );
    return keys.map(key => {
      const meta = metaMap.get(key);
      return {
        key,
        question: meta?.question?.trim() || key,
        default: meta?.default ?? '',
        hint: meta?.hint ?? '',
      };
    });
  }, [steps, workflow.variables]);
  const variableKeys = useMemo(() => variableSpecs.map(s => s.key), [variableSpecs]);

  // 初始化用户输入：优先用默认值预填
  const [variables, setVariables] = useState<Record<string, string>>(() =>
    Object.fromEntries(variableSpecs.map(s => [s.key, s.default])),
  );

  // 当工作流 spec 变化（换工作流、或重新加载）时，同步变量键：
  // - 新增的 key 填入默认值
  // - 移除的 key 删除
  // - 已有的 key 保留用户输入
  useEffect(() => {
    setVariables(prev => {
      const next: Record<string, string> = {};
      let changed = false;
      for (const spec of variableSpecs) {
        if (spec.key in prev) {
          next[spec.key] = prev[spec.key];
        } else {
          next[spec.key] = spec.default;
          changed = true;
        }
      }
      if (Object.keys(prev).length !== Object.keys(next).length) changed = true;
      return changed ? next : prev;
    });
  }, [variableSpecs]);
  const [runStates, setRunStates] = useState<InstructionRunState[]>(() =>
    steps.map((s, i) => ({
      instructionId: s.id ?? `ins_${i}`,
      content: s.content,
      status: 'pending',
      output: '',
      artifacts: [],
      toolCalls: [],
      toolResults: [],
      durationMs: 0,
    }))
  );
  const [execStatus, setExecStatus] = useState<'idle' | 'running' | 'completed' | 'failed'>('idle');
  // 跨项目运行告警 - 由 activeProject/workflow 变化驱动，避免 stale initializer
  const crossProjectWarning = useMemo<string | null>(() =>
    workflow.source_project_id && activeProject && workflow.source_project_id !== activeProject.id
      ? '此工作流从另一个项目录制，数据环境可能不同，结果可能有差异'
      : null,
    [workflow.source_project_id, activeProject],
  );
  const [warnDismissed, setWarnDismissed] = useState(false);
  const showWarning = crossProjectWarning && !warnDismissed;
  const abortRef = useRef<AbortController | null>(null);
  // 防止 workflow_complete/error 事件覆盖用户刚点击的 cancel
  const cancelledRef = useRef(false);
  const canvasEndRef = useElementAutoScroll([runStates]);

  const isRunning = execStatus === 'running';
  const isIdle = execStatus === 'idle';

  const canvasSteps = useMemo(() => runStates.map((r, i) => ({
    step_index: i,
    step_id: r.instructionId,
    step_name: `指令 ${i + 1}`,
    status: r.status,
    result: r.output.slice(0, 500),
    artifacts: r.artifacts,
    toolCalls: r.toolCalls,
    toolResults: r.toolResults,
  })), [runStates]);

  const appendToRun = useCallback((idx: number, key: 'artifacts' | 'toolCalls' | 'toolResults', item: unknown) => {
    setRunStates(prev => prev.map((r, j) =>
      j === idx ? { ...r, [key]: [...(r[key] as unknown[]), item] } : r
    ));
  }, []);

  const handleRun = useCallback(async () => {
    if (isRunning) return;
    const missing = variableKeys.filter(k => !variables[k]?.trim());
    if (missing.length > 0) {
      alert(`请填写变量: ${missing.join(', ')}`);
      return;
    }

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    cancelledRef.current = false;
    setExecStatus('running');

    setRunStates(prev => prev.map(r => ({
      ...r,
      status: 'pending' as const,
      output: '',
      artifacts: [],
      toolCalls: [],
      toolResults: [],
      error: undefined,
      durationMs: 0,
    })));

    // 累积状态直接放在 runStates 里：output 做字符串累加（而非 array.join 的 O(n²)），
    // startedAt 在 instruction_start 时写入 runStates[i] 临时字段。
    const startedAt = new Map<number, number>();

    try {
      const resp = await replayWorkflow({
        instructions: steps.map((s, i) => ({
          id: s.id ?? `ins_${i}`,
          order: s.order ?? i,
          content: s.content,
          requires_attachment: s.requires_attachment,
        })),
        variables,
        projectId: activeProject?.id ?? 'default',
      }, ctrl.signal);

      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

      await readSSEStream<Record<string, unknown>>(resp.body!, (event) => {
        if (cancelledRef.current) return;
        const idx = event._instruction_index as number | undefined;

        switch (event.type) {
          case 'instruction_start': {
            const i = event.instruction_index as number;
            startedAt.set(i, Date.now());
            setRunStates(prev => prev.map((r, j) => j === i ? { ...r, status: 'running', output: '' } : r));
            break;
          }
          case 'text': {
            if (idx === undefined) break;
            const chunk = event.content as string;
            // 增量字符串拼接，避免每帧 array.join 的二次方开销
            setRunStates(prev => prev.map((r, j) => j === idx ? { ...r, output: r.output + chunk } : r));
            break;
          }
          case 'artifact':
            if (idx !== undefined) appendToRun(idx, 'artifacts', event);
            break;
          case 'tool_call':
            if (idx !== undefined) appendToRun(idx, 'toolCalls', event);
            break;
          case 'tool_result':
            if (idx !== undefined) appendToRun(idx, 'toolResults', event);
            break;
          case 'instruction_complete': {
            const i = event.instruction_index as number;
            const status = event.status as InstructionRunState['status'];
            const elapsed = Date.now() - (startedAt.get(i) ?? Date.now());
            setRunStates(prev => prev.map((r, j) =>
              j === i ? { ...r, status, durationMs: elapsed, error: event.error as string | undefined } : r
            ));
            break;
          }
          case 'workflow_complete':
            setExecStatus(event.status === 'completed' ? 'completed' : 'failed');
            break;
          case 'error':
            setExecStatus('failed');
            break;
        }
      }, ctrl.signal);
    } catch (e: unknown) {
      if (!cancelledRef.current && !(e instanceof Error && e.name === 'AbortError')) {
        setExecStatus('failed');
      }
    }
  }, [isRunning, variableKeys, variables, steps, activeProject?.id, appendToRun]);

  // 编辑步骤并落库：保留 note/requires_attachment 等字段，只替换 content
  const handleSaveStepContent = useCallback(async (idx: number, newContent: string) => {
    const oldSteps = workflow.steps ?? [];
    const newSteps = oldSteps.map((s, j) => j === idx ? { ...s, content: newContent } : s);
    await updateCloudWorkflow(workflow.id, { steps: newSteps });
    setRunStates(prev => prev.map((r, j) => j === idx ? { ...r, content: newContent } : r));
    onWorkflowUpdate?.({ ...workflow, steps: newSteps });
  }, [workflow, onWorkflowUpdate]);

  const handleCancel = useCallback(() => {
    cancelledRef.current = true;
    abortRef.current?.abort();
    setExecStatus('failed');
    // 将仍在 running 的指令标记为 failed，避免永远转圈
    setRunStates(prev => prev.map(r => r.status === 'running' ? { ...r, status: 'failed', error: '已取消' } : r));
  }, []);

  // 组件卸载时终止进行中的请求
  useEffect(() => () => { abortRef.current?.abort(); }, []);

  return (
    <div className="flex h-full bg-zinc-950 overflow-hidden">
      <div className="w-[400px] border-r border-zinc-800 flex flex-col bg-zinc-900/20">
        <div className="p-4 border-b border-zinc-800 bg-zinc-900/50 flex items-center justify-between">
          <div className="flex items-center gap-2 min-w-0">
            <Bot className="w-4 h-4 text-indigo-400 shrink-0" />
            <span className="text-sm font-medium text-zinc-200 truncate">{workflow.name}</span>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {isRunning && (
              <Button variant="ghost" size="sm" onClick={handleCancel} className="text-red-400 hover:text-red-300 h-7 px-2 text-xs">
                <Square className="w-3 h-3 mr-1" /> 停止
              </Button>
            )}
            <Badge variant="outline" className={`text-[10px] border-zinc-700 ${
              isRunning ? 'text-indigo-400 border-indigo-500/30' :
              execStatus === 'completed' ? 'text-emerald-400 border-emerald-500/30' :
              execStatus === 'failed' ? 'text-red-400 border-red-500/30' :
              'text-zinc-500'
            }`}>
              {isRunning ? 'RUNNING' : execStatus === 'completed' ? 'DONE' : execStatus === 'failed' ? 'FAILED' : 'IDLE'}
            </Badge>
          </div>
        </div>

        <ScrollArea className="flex-1">
          <div className="p-4 space-y-4">
            {showWarning && (
              <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs text-amber-400">
                ⚠️ {crossProjectWarning}
                <button
                  className="ml-2 underline text-amber-300 hover:text-amber-200"
                  onClick={() => setWarnDismissed(true)}
                >知道了</button>
              </div>
            )}

            {variableSpecs.length > 0 && (
              <div className="space-y-2.5">
                <div>
                  <div className="text-xs font-semibold text-zinc-300">运行参数</div>
                  <p className="text-[10px] text-zinc-600 mt-0.5">本次运行前需确认的参数（录制时提取，可修改）</p>
                </div>
                {variableSpecs.map(spec => (
                  <div key={spec.key} className="space-y-1">
                    <label className="flex items-center gap-1.5 text-[11px] text-zinc-400">
                      <span className="font-medium text-zinc-300">{spec.question}</span>
                      <code className="text-[10px] text-indigo-400/70 bg-zinc-800/60 px-1 rounded">{`{{${spec.key}}}`}</code>
                    </label>
                    <Input
                      value={variables[spec.key] ?? ''}
                      onChange={(e) => setVariables(v => ({ ...v, [spec.key]: e.target.value }))}
                      disabled={isRunning}
                      placeholder={spec.default || `请填写 ${spec.question}`}
                      className="bg-zinc-800 border-zinc-800 text-zinc-100 h-9 placeholder:text-zinc-500"
                    />
                    {spec.hint && <p className="text-[10px] text-zinc-600">{spec.hint}</p>}
                  </div>
                ))}
                <div className="border-t border-zinc-800 mt-3" />
              </div>
            )}

            <div className="space-y-2">
              <div className="text-xs font-semibold text-zinc-300">指令序列</div>
              {runStates.map((r, i) => {
                const cardClass =
                  r.status === 'running' ? 'bg-indigo-500/10 border-indigo-500/30' :
                  r.status === 'completed' ? 'bg-emerald-500/5 border-emerald-500/20' :
                  r.status === 'failed' ? 'bg-red-500/10 border-red-500/30' :
                  'bg-zinc-900/50 border-zinc-800';
                const badgeClass =
                  r.status === 'completed' ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30' :
                  r.status === 'running' ? 'bg-indigo-500/15 text-indigo-400 border-indigo-500/30' :
                  r.status === 'failed' ? 'bg-red-500/15 text-red-400 border-red-500/30' :
                  'bg-zinc-800 text-zinc-500 border-zinc-700';
                return (
                  <EditableStepCard
                    key={r.instructionId}
                    index={i}
                    content={r.content}
                    canEdit={canEdit}
                    onSave={(c) => handleSaveStepContent(i, c)}
                    editDisabled={isRunning}
                    cardClassName={cardClass}
                    indexBadgeClassName={badgeClass}
                    rightBadge={
                      <div className="flex items-center gap-1.5 shrink-0">
                        {r.durationMs > 0 && (
                          <span className="text-[10px] text-zinc-600">{(r.durationMs / 1000).toFixed(1)}s</span>
                        )}
                        {STATUS_ICON[r.status]}
                      </div>
                    }
                  />
                );
              })}
            </div>
          </div>
        </ScrollArea>

        <div className="p-4 border-t border-zinc-800 bg-zinc-900/50">
          {isIdle || execStatus === 'completed' || execStatus === 'failed' ? (
            <Button
              onClick={handleRun}
              disabled={isRunning}
              className="w-full bg-indigo-600 hover:bg-indigo-700 text-white h-10"
            >
              <Send className="w-4 h-4 mr-2" /> {execStatus === 'idle' ? '运行工作流' : '再次运行'}
            </Button>
          ) : (
            <div className="text-xs text-zinc-500 text-center">
              执行中，可随时点击停止
            </div>
          )}
        </div>
      </div>

      <div className="flex-1 flex flex-col bg-zinc-950 relative">
        <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-6 bg-zinc-900/30 shrink-0">
          <div className="flex items-center gap-3">
            <LayoutDashboard className="w-4 h-4 text-emerald-400" />
            <span className="text-sm font-medium text-zinc-200">执行看板</span>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="text-xs text-zinc-400 border-zinc-700">
              {isRunning ? '实时更新中' : execStatus === 'completed' ? '已完成' : execStatus === 'failed' ? '失败' : '等待启动'}
            </Badge>
            <Button variant="ghost" size="sm" className="text-xs text-zinc-400 hover:text-zinc-100">
              <Download className="w-3.5 h-3.5 mr-1.5" /> 导出
            </Button>
          </div>
        </div>

        <WorkflowCanvas steps={canvasSteps} />
        <div ref={canvasEndRef} />
      </div>
    </div>
  );
}
