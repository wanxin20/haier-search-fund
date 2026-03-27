import { useState, useEffect, useRef, useCallback } from 'react';
import { Play, Search, GitMerge, ArrowRight, TrendingUp, Bot, User, Send, LayoutDashboard, Download, CheckCircle2, XCircle, Loader2, Circle, Pause, Square } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { getWorkflows, executeWorkflow } from '../../lib/api';
import type { WorkflowDefinition, WorkflowStepStatus } from './types';

export function Workflow() {
  const [view, setView] = useState<'list' | 'detail' | 'execution'>('list');
  const [selectedWorkflow, setSelectedWorkflow] = useState<WorkflowDefinition | null>(null);
  const [wfSearch, setWfSearch] = useState('');

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 overflow-hidden">
      {/* Header */}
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

      {/* Content */}
      <div className="flex-1 overflow-hidden relative">
        {view === 'list' && (
          <WorkflowList
            searchQuery={wfSearch}
            onSelect={(wf) => {
              setSelectedWorkflow(wf);
              setView('detail');
            }}
          />
        )}
        {view === 'detail' && <WorkflowDetail workflow={selectedWorkflow} onRun={() => setView('execution')} />}
        {view === 'execution' && selectedWorkflow && (
          <WorkflowExecutionView workflow={selectedWorkflow} />
        )}
      </div>
    </div>
  );
}

function WorkflowList({ onSelect, searchQuery }: { onSelect: (wf: WorkflowDefinition) => void; searchQuery: string }) {
  const [workflows, setWorkflows] = useState<WorkflowDefinition[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getWorkflows()
      .then((list) => { if (!cancelled) setWorkflows(list); })
      .catch((e) => { if (!cancelled) setError(e.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  const filtered = searchQuery
    ? workflows.filter((wf) => {
        const q = searchQuery.toLowerCase();
        return wf.name.toLowerCase().includes(q) || wf.description.toLowerCase().includes(q) || wf.category.toLowerCase().includes(q);
      })
    : workflows;

  return (
    <ScrollArea className="h-full">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 pb-20 p-8">
        {filtered.map((wf) => (
          <div
            key={wf.id}
            onClick={() => onSelect(wf)}
            className="group rounded-xl border border-zinc-800 bg-zinc-900/50 hover:bg-zinc-900 hover:border-indigo-500/50 transition-all cursor-pointer overflow-hidden flex flex-col h-[220px]"
          >
            <div className="p-5 flex-1 flex flex-col">
              <div className="flex justify-between items-start mb-4">
                <div className="w-10 h-10 rounded-lg bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center">
                  <GitMerge className="w-5 h-5 text-indigo-400" />
                </div>
                <Badge variant="outline" className="bg-zinc-950 border-zinc-800 text-zinc-400">
                  {wf.steps.length} 个节点
                </Badge>
              </div>
              <h3 className="text-lg font-semibold text-zinc-100 mb-2 group-hover:text-indigo-400 transition-colors">{wf.name}</h3>
              <p className="text-sm text-zinc-400 line-clamp-2 mb-4 flex-1">{wf.description}</p>
            </div>
            <div className="h-12 border-t border-zinc-800 bg-zinc-950/50 px-5 flex items-center justify-between">
              <div className="flex items-center gap-4 text-sm text-zinc-400">
                <span className="text-zinc-500 text-xs font-mono">{wf.category}</span>
              </div>
              <ArrowRight className="w-4 h-4 text-zinc-400 group-hover:text-indigo-400 transition-colors" />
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
          </div>
        )}
      </div>
    </ScrollArea>
  );
}

function WorkflowDetail({ workflow, onRun }: { workflow: WorkflowDefinition | null; onRun: () => void }) {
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
                      <div className="text-sm font-medium text-zinc-200">左侧：对话控制中心</div>
                      <div className="text-xs text-zinc-500 mt-1">针对生成结果进行持续提问与深度挖掘。</div>
                    </div>
                  </div>
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-lg bg-emerald-500/10 flex items-center justify-center shrink-0">
                      <LayoutDashboard className="w-4 h-4 text-emerald-400" />
                    </div>
                    <div>
                      <div className="text-sm font-medium text-zinc-200">右侧：流式渲染看板</div>
                      <div className="text-xs text-zinc-500 mt-1">实时展示结构化分析结果，充当 Agent 的长短期记忆空间。</div>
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
                  沉淀专家经验，固化业务审核标准。通过左右协同模式，实现"对话-自动更新看板-一键导出报告"的极简操作路径。
                </p>
              </div>
            </div>
          </div>
        </div>
      </ScrollArea>
    </div>
  );
}

interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

const STEP_ICON: Record<WorkflowStepStatus['status'], React.ReactNode> = {
  pending: <Circle className="w-4 h-4 text-zinc-600" />,
  running: <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />,
  completed: <CheckCircle2 className="w-4 h-4 text-emerald-400" />,
  failed: <XCircle className="w-4 h-4 text-red-400" />,
  paused: <Pause className="w-4 h-4 text-amber-400" />,
};

function WorkflowExecutionView({ workflow }: { workflow: WorkflowDefinition }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [followUpInput, setFollowUpInput] = useState('');
  const [executionStatus, setExecutionStatus] = useState<'idle' | 'running' | 'completed' | 'failed'>('idle');
  const [stepStatuses, setStepStatuses] = useState<WorkflowStepStatus[]>([]);
  const abortRef = useRef<AbortController | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const scrollRafRef = useRef(0);

  const isStarted = executionStatus !== 'idle';
  const isRunning = executionStatus === 'running';

  // Throttled auto-scroll via rAF
  useEffect(() => {
    cancelAnimationFrame(scrollRafRef.current);
    scrollRafRef.current = requestAnimationFrame(() => {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    });
    return () => cancelAnimationFrame(scrollRafRef.current);
  }, [messages]);

  // Initialize step statuses from workflow definition
  const initSteps = useCallback((): WorkflowStepStatus[] => {
    return workflow.steps.map((s, i) => ({
      step_index: i,
      step_id: s.id,
      step_name: s.name,
      status: 'pending' as const,
    }));
  }, [workflow]);

  const appendMsg = useCallback((msg: ChatMessage) => {
    setMessages((prev) => [...prev, msg]);
  }, []);

  const updateLastAssistant = useCallback((text: string) => {
    setMessages((prev) => {
      const copy = [...prev];
      for (let i = copy.length - 1; i >= 0; i--) {
        if (copy[i].role === 'assistant') {
          copy[i] = { ...copy[i], content: copy[i].content + text };
          break;
        }
      }
      return copy;
    });
  }, []);

  const updateStep = useCallback((index: number, patch: Partial<WorkflowStepStatus>) => {
    setStepStatuses((prev) => prev.map((s, i) => (i === index ? { ...s, ...patch } : s)));
  }, []);

  const handleStart = useCallback(async (input: string) => {
    if (!input.trim() || executionStatus === 'running') return;

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setExecutionStatus('running');
    const steps = initSteps();
    setStepStatuses(steps);
    setMessages([{ role: 'user', content: input }]);

    try {
      const resp = await executeWorkflow(workflow.id, input, {}, ctrl.signal);
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status}: ${resp.statusText}`);
      }

      const reader = resp.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split('\n\n');
        buffer = frames.pop() ?? '';

        for (const frame of frames) {
          if (!frame.startsWith('data: ')) continue;
          let event: Record<string, unknown>;
          try {
            event = JSON.parse(frame.slice(6));
          } catch {
            continue;
          }

          switch (event.type) {
            case 'workflow_start':
              appendMsg({ role: 'system', content: `工作流启动，共 ${event.total_steps} 个步骤` });
              break;

            case 'workflow_step_start': {
              const idx = event.step_index as number;
              updateStep(idx, { status: 'running' });
              setMessages((prev) => [
                ...prev,
                { role: 'system', content: `▶ 步骤 ${idx + 1}/${steps.length}: ${event.step_name}` },
                { role: 'assistant', content: '' },
              ]);
              break;
            }

            case 'text':
              updateLastAssistant(event.content as string);
              break;

            case 'workflow_step_complete': {
              const idx = event.step_index as number;
              const status = event.status as WorkflowStepStatus['status'];
              updateStep(idx, { status, result: event.result as string });
              if (status === 'failed') {
                appendMsg({ role: 'system', content: `✗ 步骤 ${idx + 1} 失败` });
              }
              break;
            }

            case 'workflow_complete': {
              const finalStatus = event.status as 'completed' | 'failed';
              setExecutionStatus(finalStatus);
              appendMsg({
                role: 'system',
                content: finalStatus === 'completed' ? '✓ 工作流执行完成' : '✗ 工作流执行失败',
              });
              break;
            }

            case 'done':
              break;
          }
        }
      }
    } catch (e: unknown) {
      if (e instanceof Error && e.name !== 'AbortError') {
        setExecutionStatus('failed');
        appendMsg({ role: 'system', content: `错误: ${e.message}` });
      }
    } finally {
      setExecutionStatus((s) => (s === 'running' ? 'failed' : s));
    }
  }, [workflow, executionStatus, initSteps, appendMsg, updateLastAssistant, updateStep]);

  const handleCancel = useCallback(() => {
    abortRef.current?.abort();
    setExecutionStatus('failed');
    appendMsg({ role: 'system', content: '工作流已取消' });
  }, [appendMsg]);

  return (
    <div className="flex h-full bg-zinc-950 overflow-hidden">
      {/* Left: Chat Control */}
      <div className="w-[450px] border-r border-zinc-800 flex flex-col bg-zinc-900/20">
        <div className="p-4 border-b border-zinc-800 bg-zinc-900/50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot className="w-4 h-4 text-indigo-400" />
            <span className="text-sm font-medium text-zinc-200">{workflow.name}</span>
          </div>
          <div className="flex items-center gap-2">
            {isRunning && (
              <Button variant="ghost" size="sm" onClick={handleCancel} className="text-red-400 hover:text-red-300 h-7 px-2 text-xs">
                <Square className="w-3 h-3 mr-1" /> 停止
              </Button>
            )}
            <Badge variant="outline" className={`text-[10px] border-zinc-700 ${
              isRunning ? 'text-indigo-400 border-indigo-500/30' :
              executionStatus === 'completed' ? 'text-emerald-400 border-emerald-500/30' :
              executionStatus === 'failed' ? 'text-red-400 border-red-500/30' :
              'text-zinc-500'
            }`}>
              {isRunning ? 'RUNNING' : executionStatus === 'completed' ? 'DONE' : executionStatus === 'failed' ? 'FAILED' : 'IDLE'}
            </Badge>
          </div>
        </div>

        <ScrollArea className="flex-1">
          <div className="space-y-4 p-4">
            {!isStarted ? (
              <div className="py-20 text-center space-y-4">
                <div className="w-16 h-16 rounded-full bg-indigo-500/10 flex items-center justify-center mx-auto border border-indigo-500/20">
                  <Play className="w-8 h-8 text-indigo-400" />
                </div>
                <h3 className="text-lg font-medium text-zinc-200">准备就绪</h3>
                <p className="text-sm text-zinc-400 px-10">输入分析主题以启动工作流。</p>
                <div className="px-8 pt-4">
                  <Input
                    placeholder="例如：新能源汽车产业链..."
                    className="bg-zinc-900 border-zinc-800 text-center mb-3"
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.nativeEvent.isComposing) handleStart((e.target as HTMLInputElement).value);
                    }}
                  />
                </div>
              </div>
            ) : (
              messages.map((msg, i) => {
                if (msg.role === 'system') {
                  return (
                    <div key={i} className="text-center">
                      <span className="text-[11px] text-zinc-500 bg-zinc-900/50 px-3 py-1 rounded-full">{msg.content}</span>
                    </div>
                  );
                }
                if (msg.role === 'assistant' && !msg.content) return null;
                return (
                  <div key={i} className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
                    <div
                      className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 ${
                        msg.role === 'assistant' ? 'bg-indigo-600/20 border border-indigo-500/30' : 'bg-zinc-800'
                      }`}
                    >
                      {msg.role === 'assistant' ? (
                        <Bot className="w-4 h-4 text-indigo-400" />
                      ) : (
                        <User className="w-4 h-4 text-zinc-400" />
                      )}
                    </div>
                    <div
                      className={`p-3 rounded-lg text-sm leading-relaxed max-w-[340px] ${
                        msg.role === 'assistant'
                          ? 'bg-zinc-900/80 text-zinc-300 border border-zinc-800'
                          : 'bg-indigo-600 text-white'
                      }`}
                    >
                      {msg.content}
                    </div>
                  </div>
                );
              })
            )}
            <div ref={chatEndRef} />
          </div>
        </ScrollArea>

        <div className="p-4 border-t border-zinc-800 bg-zinc-900/50">
          <div className="relative">
            <Input
              disabled={isStarted}
              value={followUpInput}
              onChange={(e) => setFollowUpInput(e.target.value)}
              placeholder={isRunning ? '工作流执行中...' : isStarted ? '工作流已结束' : '输入分析主题以启动工作流...'}
              className="bg-zinc-950 border-zinc-800 pr-10"
              onKeyDown={(e) => e.key === 'Enter' && !e.nativeEvent.isComposing && !isStarted && handleStart(followUpInput)}
            />
            <Button
              size="icon"
              variant="ghost"
              className="absolute right-1 top-1 h-8 w-8 text-zinc-500"
              disabled={isStarted}
              onClick={() => handleStart(followUpInput)}
            >
              <Send className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </div>

      {/* Right: Step Progress + Results */}
      <div className="flex-1 flex flex-col bg-black relative">
        <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-6 bg-zinc-900/30 backdrop-blur-md shrink-0">
          <div className="flex items-center gap-3">
            <LayoutDashboard className="w-4 h-4 text-emerald-400" />
            <span className="text-sm font-medium text-zinc-200">分析看板</span>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" className="text-xs text-zinc-400 hover:text-zinc-100">
              <Download className="w-3.5 h-3.5 mr-1.5" /> 导出报告
            </Button>
          </div>
        </div>

        <ScrollArea className="flex-1">
          <div className="p-6 max-w-4xl mx-auto space-y-4">
            {stepStatuses.length === 0 ? (
              <div className="h-[60vh] flex flex-col items-center justify-center text-zinc-600 border-2 border-dashed border-zinc-800 rounded-3xl">
                <LayoutDashboard className="w-12 h-12 mb-4 opacity-20" />
                <p className="text-sm font-mono uppercase tracking-widest">启动工作流后查看进度</p>
              </div>
            ) : (
              stepStatuses.map((step) => (
                <div key={step.step_id} className={`rounded-xl border p-4 transition-colors ${
                  step.status === 'running' ? 'border-indigo-500/40 bg-indigo-500/5' :
                  step.status === 'completed' ? 'border-emerald-500/30 bg-emerald-500/5' :
                  step.status === 'failed' ? 'border-red-500/30 bg-red-500/5' :
                  step.status === 'paused' ? 'border-amber-500/30 bg-amber-500/5' :
                  'border-zinc-800 bg-zinc-900/30'
                }`}>
                  <div className="flex items-center gap-3 mb-2">
                    {STEP_ICON[step.status]}
                    <span className="text-sm font-medium text-zinc-200">
                      {step.step_index + 1}. {step.step_name}
                    </span>
                    <Badge variant="outline" className={`ml-auto text-[10px] ${
                      step.status === 'running' ? 'text-indigo-400 border-indigo-500/30' :
                      step.status === 'completed' ? 'text-emerald-400 border-emerald-500/30' :
                      step.status === 'failed' ? 'text-red-400 border-red-500/30' :
                      'text-zinc-600 border-zinc-800'
                    }`}>
                      {step.status.toUpperCase()}
                    </Badge>
                  </div>
                  {step.result && (
                    <div className="mt-2 text-xs text-zinc-400 leading-relaxed whitespace-pre-wrap pl-7">
                      {step.result}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}

