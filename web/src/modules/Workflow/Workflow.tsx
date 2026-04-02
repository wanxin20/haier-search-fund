import { useState, useRef, useCallback } from 'react';
import { Play, Search, GitMerge, Bot, User, Send, LayoutDashboard, Download, Square, Loader2 } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { executeWorkflow } from '../../lib/api';
import { WorkflowCanvas } from './WorkflowCanvas';
import { useElementAutoScroll } from '../../hooks/useAutoScroll';
import { readSSEStream } from '../../lib/sse';
import type { WorkflowDefinition, WorkflowStepStatus, WorkflowArtifactEvent, WorkflowToolCallEvent, WorkflowToolResultEvent } from './types';
import { WorkflowList, WorkflowDetail } from './WorkflowList';

export function Workflow() {
  const [view, setView] = useState<'list' | 'detail' | 'execution'>('list');
  const [selectedWorkflow, setSelectedWorkflow] = useState<WorkflowDefinition | null>(null);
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

// ── Workflow Execution ──

interface WorkflowMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

function WorkflowExecutionView({ workflow }: { workflow: WorkflowDefinition }) {
  const [messages, setMessages] = useState<WorkflowMessage[]>([]);
  const [followUpInput, setFollowUpInput] = useState('');
  const [executionStatus, setExecutionStatus] = useState<'idle' | 'running' | 'completed' | 'failed'>('idle');
  const [stepStatuses, setStepStatuses] = useState<WorkflowStepStatus[]>([]);
  const abortRef = useRef<AbortController | null>(null);
  const chatEndRef = useElementAutoScroll([messages]);

  const isStarted = executionStatus !== 'idle';
  const isRunning = executionStatus === 'running';

  const initSteps = useCallback((): WorkflowStepStatus[] => {
    return workflow.steps.map((s, i) => ({
      step_index: i,
      step_id: s.id,
      step_name: s.name,
      status: 'pending' as const,
      artifacts: [],
      toolCalls: [],
      toolResults: [],
    }));
  }, [workflow]);

  const appendMsg = useCallback((msg: WorkflowMessage) => {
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

  const appendToStep = useCallback(<K extends 'artifacts' | 'toolCalls' | 'toolResults'>(
    index: number, field: K, value: WorkflowStepStatus[K][number],
  ) => {
    setStepStatuses(prev => prev.map((s, i) =>
      i === index ? { ...s, [field]: [...s[field], value] } : s
    ));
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

      await readSSEStream<Record<string, unknown>>(resp.body!, (event) => {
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
            case 'artifact': {
              const idx = event._step_index as number;
              if (idx != null) appendToStep(idx, 'artifacts', event as unknown as WorkflowArtifactEvent);
              break;
            }
            case 'tool_call': {
              const idx = event._step_index as number;
              if (idx != null) appendToStep(idx, 'toolCalls', event as unknown as WorkflowToolCallEvent);
              break;
            }
            case 'tool_result': {
              const idx = event._step_index as number;
              if (idx != null) appendToStep(idx, 'toolResults', event as unknown as WorkflowToolResultEvent);
              break;
            }
            case 'done':
              break;
          }
      }, ctrl.signal);
    } catch (e: unknown) {
      if (e instanceof Error && e.name !== 'AbortError') {
        setExecutionStatus('failed');
        appendMsg({ role: 'system', content: `错误: ${e.message}` });
      }
    } finally {
      setExecutionStatus((s) => (s === 'running' ? 'failed' : s));
    }
  }, [workflow, executionStatus, initSteps, appendMsg, updateLastAssistant, updateStep, appendToStep]);

  const handleCancel = useCallback(() => {
    abortRef.current?.abort();
    setExecutionStatus('failed');
    appendMsg({ role: 'system', content: '工作流已取消' });
  }, [appendMsg]);

  return (
    <div className="flex h-full bg-zinc-950 overflow-hidden">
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

      <div className="flex-1 flex flex-col bg-black relative">
        <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-6 bg-zinc-900/30 backdrop-blur-md shrink-0">
          <div className="flex items-center gap-3">
            <LayoutDashboard className="w-4 h-4 text-emerald-400" />
            <span className="text-sm font-medium text-zinc-200">分析看板</span>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="text-xs text-zinc-400 border-zinc-700">
              {executionStatus === 'running' ? '实时更新中' : executionStatus === 'completed' ? '已完成' : executionStatus === 'failed' ? '失败' : '等待启动'}
            </Badge>
            <Button variant="ghost" size="sm" className="text-xs text-zinc-400 hover:text-zinc-100">
              <Download className="w-3.5 h-3.5 mr-1.5" /> 导出报告
            </Button>
          </div>
        </div>

        <WorkflowCanvas steps={stepStatuses} />
      </div>
    </div>
  );
}
