import { useState } from 'react';
import { Play, Search, GitMerge, ArrowRight, TrendingUp, Bot, User, Send, LayoutDashboard, Download } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import type { WorkflowDefinition } from './types';

export function Workflow() {
  const [view, setView] = useState<'list' | 'detail' | 'execution'>('list');
  const [selectedWorkflow, setSelectedWorkflow] = useState<WorkflowDefinition | null>(null);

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
            <Input placeholder="搜索工作流..." className="pl-9 bg-zinc-900 border-zinc-800 h-9" />
          </div>
        )}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-hidden relative">
        {view === 'list' && (
          <WorkflowList
            onSelect={(wf) => {
              setSelectedWorkflow(wf);
              setView('detail');
            }}
          />
        )}
        {view === 'detail' && <WorkflowDetail workflow={selectedWorkflow} onRun={() => setView('execution')} />}
        {view === 'execution' && <WorkflowExecutionView />}
      </div>
    </div>
  );
}

function WorkflowList({ onSelect }: { onSelect: (wf: WorkflowDefinition) => void }) {
  const [workflows] = useState<WorkflowDefinition[]>([]);
  const loading = false;

  return (
    <ScrollArea className="h-full p-8">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 pb-20">
        {workflows.map((wf) => (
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

        {!loading && workflows.length === 0 && (
          <div className="col-span-full text-center py-16 text-zinc-500">
            <GitMerge className="w-12 h-12 mx-auto mb-4 text-zinc-700" />
            <p className="text-lg">工作流功能开发中</p>
            <p className="text-sm mt-1">敬请期待</p>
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

      <ScrollArea className="flex-1 p-8 bg-zinc-950">
        <div className="max-w-4xl mx-auto">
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
  role: 'user' | 'assistant';
  content: string;
}

function WorkflowExecutionView() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [followUpInput, setFollowUpInput] = useState('');
  const [isStarted, setIsStarted] = useState(false);

  const handleStart = (input: string) => {
    if (!input.trim()) return;
    setIsStarted(true);
    setMessages([
      { role: 'user', content: `开始执行工作流：${input}` },
      { role: 'assistant', content: '工作流功能正在接入后端 API，敬请期待。' },
    ]);
  };

  const handleFollowUp = () => {
    if (!followUpInput.trim()) return;
    const userMsg = followUpInput;
    setFollowUpInput('');
    setMessages((prev) => [
      ...prev,
      { role: 'user', content: userMsg },
      { role: 'assistant', content: '工作流 API 尚未接入，无法处理该请求。' },
    ]);
  };

  return (
    <div className="flex h-full bg-zinc-950 overflow-hidden">
      {/* Left: Chat Control */}
      <div className="w-[450px] border-r border-zinc-800 flex flex-col bg-zinc-900/20">
        <div className="p-4 border-b border-zinc-800 bg-zinc-900/50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot className="w-4 h-4 text-indigo-400" />
            <span className="text-sm font-medium text-zinc-200">工作流助手</span>
          </div>
          <Badge variant="outline" className="text-[10px] border-zinc-700 text-zinc-500">
            {isStarted ? 'ACTIVE' : 'IDLE'}
          </Badge>
        </div>

        <ScrollArea className="flex-1 p-4">
          <div className="space-y-6">
            {!isStarted ? (
              <div className="py-20 text-center space-y-4">
                <div className="w-16 h-16 rounded-full bg-indigo-500/10 flex items-center justify-center mx-auto border border-indigo-500/20">
                  <Play className="w-8 h-8 text-indigo-400" />
                </div>
                <h3 className="text-lg font-medium text-zinc-200">准备就绪</h3>
                <p className="text-sm text-zinc-400 px-10">上传 BP 文件或输入项目名称以启动自动化深度挖掘流程。</p>
                <div className="px-8 pt-4">
                  <Input
                    placeholder="输入项目名称..."
                    className="bg-zinc-900 border-zinc-800 text-center mb-3"
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') handleStart((e.target as HTMLInputElement).value);
                    }}
                  />
                  <Button
                    onClick={() => handleStart('示例项目')}
                    className="w-full bg-indigo-600 hover:bg-indigo-700"
                  >
                    启动工作流
                  </Button>
                </div>
              </div>
            ) : (
              messages.map((msg, i) => (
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
                    className={`p-3 rounded-lg text-sm leading-relaxed ${
                      msg.role === 'assistant'
                        ? 'bg-zinc-900/80 text-zinc-300 border border-zinc-800'
                        : 'bg-indigo-600 text-white'
                    }`}
                  >
                    {msg.content}
                  </div>
                </div>
              ))
            )}
          </div>
        </ScrollArea>

        <div className="p-4 border-t border-zinc-800 bg-zinc-900/50">
          <div className="relative">
            <Input
              disabled={!isStarted}
              value={followUpInput}
              onChange={(e) => setFollowUpInput(e.target.value)}
              placeholder={!isStarted ? '请先启动工作流...' : '针对分析结果继续提问...'}
              className="bg-zinc-950 border-zinc-800 pr-10"
              onKeyDown={(e) => e.key === 'Enter' && !e.nativeEvent.isComposing && handleFollowUp()}
            />
            <Button
              size="icon"
              variant="ghost"
              className="absolute right-1 top-1 h-8 w-8 text-zinc-500"
              disabled={!isStarted}
              onClick={handleFollowUp}
            >
              <Send className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </div>

      {/* Right: Canvas */}
      <div className="flex-1 flex flex-col bg-black relative">
        <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-6 bg-zinc-900/30 backdrop-blur-md sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <LayoutDashboard className="w-4 h-4 text-emerald-400" />
            <span className="text-sm font-medium text-zinc-200">分析看板 (Artifact)</span>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" className="text-xs text-zinc-400 hover:text-zinc-100">
              <Download className="w-3.5 h-3.5 mr-1.5" /> 导出报告
            </Button>
          </div>
        </div>

        <ScrollArea className="flex-1">
          <div className="p-8 max-w-4xl mx-auto">
            <div className="h-[60vh] flex flex-col items-center justify-center text-zinc-600 border-2 border-dashed border-zinc-800 rounded-3xl">
              <LayoutDashboard className="w-12 h-12 mb-4 opacity-20" />
              <p className="text-sm font-mono uppercase tracking-widest">工作流 API 接入中，敬请期待</p>
            </div>
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}

