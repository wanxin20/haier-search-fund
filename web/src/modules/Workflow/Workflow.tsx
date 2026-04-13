import { useState, useRef, useCallback, useMemo } from 'react';
import {
  Play, Search, GitMerge, Bot, Send, LayoutDashboard,
  Download, Square, Loader2, RotateCcw, CheckCircle2,
  XCircle, Circle, ChevronRight, Settings,
} from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { executeNode } from '../../lib/api';
import { WorkflowCanvas } from './WorkflowCanvas';
import { NodeConfigPanel } from './NodeConfigPanel';
import { useElementAutoScroll } from '../../hooks/useAutoScroll';
import { readSSEStream } from '../../lib/sse';
import type {
  WorkflowDefinition, WorkflowStepStatus, NodeRunState, NodeConfig,
  WorkflowArtifactEvent, WorkflowToolCallEvent, WorkflowToolResultEvent,
} from './types';
import { WorkflowList, WorkflowDetail } from './WorkflowList';
import { WorkflowCreator } from './WorkflowCreator';

export function Workflow() {
  const [view, setView] = useState<'list' | 'detail' | 'execution' | 'create'>('list');
  const [selectedWorkflow, setSelectedWorkflow] = useState<WorkflowDefinition | null>(null);
  const [wfSearch, setWfSearch] = useState('');
  const [listKey, setListKey] = useState(0);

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
          <div className="flex items-center gap-3">
            <div className="relative w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-zinc-400" />
              <Input
                placeholder="搜索工作流..."
                value={wfSearch}
                onChange={(e) => setWfSearch(e.target.value)}
                className="pl-9 bg-zinc-900 border-zinc-800 h-9"
              />
            </div>
            <Button
              size="sm"
              onClick={() => setView('create')}
              className="bg-indigo-600 hover:bg-indigo-700 text-white h-9 px-4 text-xs"
            >
              <Play className="w-3.5 h-3.5 mr-1.5" /> 创建工作流
            </Button>
          </div>
        )}
      </div>

      <div className="flex-1 overflow-hidden relative">
        {view === 'list' && (
          <WorkflowList
            key={listKey}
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
        {view === 'create' && (
          <WorkflowCreator
            onBack={() => setView('list')}
            onCreated={() => { setListKey(k => k + 1); setView('list'); }}
          />
        )}
      </div>
    </div>
  );
}

const NODE_STATUS_ICON: Record<NodeRunState['status'], React.ReactNode> = {
  pending: <Circle className="w-3.5 h-3.5 text-zinc-600" />,
  running: <Loader2 className="w-3.5 h-3.5 text-indigo-400 animate-spin" />,
  completed: <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />,
  failed: <XCircle className="w-3.5 h-3.5 text-red-400" />,
};

function stepToNodeConfig(step: WorkflowDefinition['steps'][number]): NodeConfig {
  return {
    system_prompt: step.system_prompt ?? (step.config?.prompt as string) ?? '',
    model: step.model,
    tools: step.tools,
    mcp_servers: step.mcp_servers,
    skills: step.skills,
    max_turns: step.max_turns,
  };
}

function WorkflowExecutionView({ workflow }: { workflow: WorkflowDefinition }) {
  const [nodeStates, setNodeStates] = useState<NodeRunState[]>(() =>
    workflow.steps.map((step) => ({
      nodeId: step.id,
      nodeName: step.name,
      config: stepToNodeConfig(step),
      status: 'pending',
      input: '',
      output: '',
      artifacts: [],
      toolCalls: [],
      toolResults: [],
      durationMs: 0,
    }))
  );

  const [userInput, setUserInput] = useState('');
  const [workflowStatus, setWorkflowStatus] = useState<'idle' | 'running' | 'completed' | 'failed'>('idle');
  const [activeNodeIndex, setActiveNodeIndex] = useState<number>(0);
  const [showConfig, setShowConfig] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const startInputRef = useRef<HTMLInputElement>(null);
  const canvasEndRef = useElementAutoScroll([nodeStates]);
  // 用 ref 持有最新 nodeStates，避免 runSingleNode 闭包过期
  const nodeStatesRef = useRef(nodeStates);
  nodeStatesRef.current = nodeStates;

  const isIdle = workflowStatus === 'idle';
  const isRunning = workflowStatus === 'running';

  const stepStatuses = useMemo<WorkflowStepStatus[]>(() =>
    nodeStates.map((ns, i) => ({
      step_index: i,
      step_id: ns.nodeId,
      step_name: ns.nodeName,
      status: ns.status,
      result: ns.output.slice(0, 500),
      artifacts: ns.artifacts,
      toolCalls: ns.toolCalls,
      toolResults: ns.toolResults,
    })),
    [nodeStates],
  );

  const updateNode = useCallback((index: number, patch: Partial<NodeRunState>) => {
    setNodeStates(prev => prev.map((n, i) => i === index ? { ...n, ...patch } : n));
  }, []);

  const updateNodeConfig = useCallback((index: number, config: NodeConfig) => {
    setNodeStates(prev => prev.map((n, i) => i === index ? { ...n, config } : n));
  }, []);

  const appendToNodeArray = useCallback((
    nodeIndex: number,
    key: 'artifacts' | 'toolCalls' | 'toolResults',
    item: unknown,
  ) => {
    setNodeStates(prev => prev.map((n, i) =>
      i === nodeIndex ? { ...n, [key]: [...(n[key] as unknown[]), item] } : n
    ));
  }, []);

  // 读取最新 nodeStates 的 config，不依赖闭包
  const runSingleNode = useCallback(async (
    nodeIndex: number,
    input: string,
    signal: AbortSignal,
  ): Promise<string> => {
    const node = nodeStatesRef.current[nodeIndex];
    if (!node) throw new Error(`节点 ${nodeIndex} 不存在`);

    const config = node.config;
    const startTime = Date.now();
    updateNode(nodeIndex, {
      status: 'running',
      input,
      output: '',
      artifacts: [],
      toolCalls: [],
      toolResults: [],
      error: undefined,
      durationMs: 0,
    });
    setActiveNodeIndex(nodeIndex);

    let outputParts: string[] = [];

    try {
      const resp = await executeNode({
        system_prompt: config.system_prompt,
        input,
        model: config.model,
        tools: config.tools,
        mcp_servers: config.mcp_servers,
        skills: config.skills,
        max_turns: config.max_turns,
      }, signal);

      if (!resp.ok) throw new Error(`HTTP ${resp.status}: ${resp.statusText}`);

      await readSSEStream<Record<string, unknown>>(resp.body!, (event) => {
        switch (event.type) {
          case 'text':
            outputParts.push(event.content as string);
            updateNode(nodeIndex, { output: outputParts.join('') });
            break;
          case 'artifact':
            appendToNodeArray(nodeIndex, 'artifacts', event);
            break;
          case 'tool_call':
            appendToNodeArray(nodeIndex, 'toolCalls', event);
            break;
          case 'tool_result':
            appendToNodeArray(nodeIndex, 'toolResults', event);
            break;
        }
      }, signal);

      const finalOutput = outputParts.join('');
      updateNode(nodeIndex, {
        status: 'completed',
        output: finalOutput,
        durationMs: Date.now() - startTime,
      });
      return finalOutput;

    } catch (e: unknown) {
      if (e instanceof Error && e.name === 'AbortError') throw e;
      const msg = e instanceof Error ? e.message : String(e);
      updateNode(nodeIndex, {
        status: 'failed',
        error: msg,
        durationMs: Date.now() - startTime,
      });
      throw e;
    }
  }, [updateNode, appendToNodeArray]);

  const handleRunAll = useCallback(async (input: string) => {
    if (!input.trim() || isRunning) return;

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setWorkflowStatus('running');
    setUserInput(input);

    setNodeStates(prev => prev.map(n => ({
      ...n,
      status: 'pending' as const,
      input: '',
      output: '',
      artifacts: [],
      toolCalls: [],
      toolResults: [],
      error: undefined,
      durationMs: 0,
    })));

    let currentInput = input;

    try {
      for (let i = 0; i < workflow.steps.length; i++) {
        if (ctrl.signal.aborted) break;
        currentInput = await runSingleNode(i, currentInput, ctrl.signal);
      }
      setWorkflowStatus('completed');
    } catch {
      setWorkflowStatus('failed');
    }
  }, [workflow, isRunning, runSingleNode]);

  const handleRerunNode = useCallback(async (nodeIndex: number) => {
    if (isRunning) return;

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setWorkflowStatus('running');

    const input = nodeIndex === 0 ? userInput : nodeStatesRef.current[nodeIndex - 1]?.output || userInput;

    try {
      await runSingleNode(nodeIndex, input, ctrl.signal);
      setWorkflowStatus('completed');
    } catch {
      setWorkflowStatus('failed');
    }
  }, [isRunning, userInput, runSingleNode]);

  const handleCancel = useCallback(() => {
    abortRef.current?.abort();
    setWorkflowStatus('failed');
  }, []);

  const selectedNode = nodeStates[activeNodeIndex];

  return (
    <div className="flex h-full bg-zinc-950 overflow-hidden">
      {/* 左侧：节点列表 + 配置面板 */}
      <div className="w-[380px] border-r border-zinc-800 flex flex-col bg-zinc-900/20">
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
              workflowStatus === 'completed' ? 'text-emerald-400 border-emerald-500/30' :
              workflowStatus === 'failed' ? 'text-red-400 border-red-500/30' :
              'text-zinc-500'
            }`}>
              {isRunning ? 'RUNNING' : workflowStatus === 'completed' ? 'DONE' : workflowStatus === 'failed' ? 'FAILED' : 'IDLE'}
            </Badge>
          </div>
        </div>

        <ScrollArea className="flex-1">
          <div className="p-3 space-y-1">
            {nodeStates.map((node, i) => (
              <div
                key={node.nodeId}
                onClick={() => { setActiveNodeIndex(i); setShowConfig(true); }}
                className={`group flex items-center gap-3 p-3 rounded-lg cursor-pointer transition-all ${
                  activeNodeIndex === i
                    ? 'bg-indigo-500/10 border border-indigo-500/30'
                    : 'hover:bg-zinc-900/80 border border-transparent'
                }`}
              >
                <div className={`w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold shrink-0 ${
                  node.status === 'completed' ? 'bg-emerald-500/10 text-emerald-400' :
                  node.status === 'running' ? 'bg-indigo-500/10 text-indigo-400' :
                  node.status === 'failed' ? 'bg-red-500/10 text-red-400' :
                  'bg-zinc-800 text-zinc-500'
                }`}>
                  {i + 1}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-sm font-medium text-zinc-200 truncate">{node.nodeName}</div>
                  {node.durationMs > 0 && (
                    <div className="text-[10px] text-zinc-600">{(node.durationMs / 1000).toFixed(1)}s</div>
                  )}
                </div>
                <div className="flex items-center gap-1.5">
                  {NODE_STATUS_ICON[node.status]}
                  {node.status !== 'pending' && node.status !== 'running' && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-6 w-6 p-0 text-zinc-600 hover:text-indigo-400 opacity-0 group-hover:opacity-100 transition-opacity"
                      onClick={(e) => { e.stopPropagation(); handleRerunNode(i); }}
                      disabled={isRunning}
                      title="重跑此节点"
                    >
                      <RotateCcw className="w-3 h-3" />
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>

          {showConfig && selectedNode && (
            <div className="px-3 pb-4">
              <div className="flex items-center justify-between mb-3 px-1">
                <div className="flex items-center gap-1.5 text-xs font-medium text-zinc-400">
                  <Settings className="w-3 h-3" />
                  节点配置
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-6 px-2 text-[10px] text-zinc-600 hover:text-zinc-300"
                  onClick={() => setShowConfig(false)}
                >
                  收起
                </Button>
              </div>
              <div className="p-3 rounded-xl border border-zinc-800 bg-zinc-900/50">
                <NodeConfigPanel
                  config={selectedNode.config}
                  onChange={(cfg) => updateNodeConfig(activeNodeIndex, cfg)}
                  disabled={isRunning}
                />
              </div>
            </div>
          )}
        </ScrollArea>

        <div className="p-4 border-t border-zinc-800 bg-zinc-900/50">
          {isIdle ? (
            <div className="relative">
              <Input
                ref={startInputRef}
                placeholder="输入分析主题以启动工作流..."
                className="bg-zinc-800 border-zinc-800 pr-10"
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
                    handleRunAll((e.target as HTMLInputElement).value);
                  }
                }}
              />
              <Button
                size="icon"
                variant="ghost"
                className="absolute right-1 top-1 h-8 w-8 text-zinc-500 hover:text-indigo-400"
                onClick={() => {
                  if (startInputRef.current?.value) handleRunAll(startInputRef.current.value);
                }}
              >
                <Send className="w-4 h-4" />
              </Button>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <div className="flex-1 text-xs text-zinc-500 truncate">
                <span className="text-zinc-600">输入:</span> {userInput}
              </div>
              {!isRunning && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-7 px-2 text-xs text-indigo-400 hover:text-indigo-300 shrink-0"
                  onClick={() => handleRunAll(userInput)}
                >
                  <RotateCcw className="w-3 h-3 mr-1" /> 重跑全部
                </Button>
              )}
            </div>
          )}
        </div>
      </div>

      {/* 右侧：执行看板 */}
      <div className="flex-1 flex flex-col bg-zinc-950 relative">
        <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-6 bg-zinc-900/30 backdrop-blur-md shrink-0">
          <div className="flex items-center gap-3">
            <LayoutDashboard className="w-4 h-4 text-emerald-400" />
            <span className="text-sm font-medium text-zinc-200">分析看板</span>
            {activeNodeIndex >= 0 && nodeStates[activeNodeIndex] && (
              <>
                <ChevronRight className="w-3 h-3 text-zinc-700" />
                <span className="text-sm text-zinc-400">{nodeStates[activeNodeIndex].nodeName}</span>
              </>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="text-xs text-zinc-400 border-zinc-700">
              {isRunning ? '实时更新中' : workflowStatus === 'completed' ? '已完成' : workflowStatus === 'failed' ? '失败' : '等待启动'}
            </Badge>
            <Button variant="ghost" size="sm" className="text-xs text-zinc-400 hover:text-zinc-100">
              <Download className="w-3.5 h-3.5 mr-1.5" /> 导出报告
            </Button>
          </div>
        </div>

        <WorkflowCanvas steps={stepStatuses} />
        <div ref={canvasEndRef} />
      </div>
    </div>
  );
}
