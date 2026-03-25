import { useState } from 'react';
import { Play, Search, GitMerge, ArrowRight, CheckCircle2, Loader2, BarChart3, TrendingUp, AlertTriangle, Bot, User, Send, LayoutDashboard, Download } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';

export function Workflow() {
  const [view, setView] = useState<'list' | 'detail' | 'execution'>('list');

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
        {view === 'list' && <WorkflowList onSelect={() => setView('detail')} />}
        {view === 'detail' && <WorkflowDetail onRun={() => setView('execution')} />}
        {view === 'execution' && <WorkflowExecution />}
      </div>
    </div>
  );
}

function WorkflowList({ onSelect }: { onSelect: () => void }) {
  const workflows = [
    { name: 'BP 深度挖掘', desc: '全自动化深度分析：BP 解析 -> 竞品对标 -> 风险探测 -> 协同评估', nodes: 6, uses: '4.2k', rating: 4.9, trending: true },
    { name: '财务尽调自动化', desc: '财报扫描 -> 平衡校验 -> 异常发现 -> 估值建模', nodes: 4, uses: '850', rating: 4.8 },
    { name: '投后合规监控', desc: '运营报告抓取 -> 条款对比 -> 合规性核查 -> 预警通知', nodes: 4, uses: '2.1k', rating: 4.7 },
    { name: '退出路径模拟', desc: '市场信号监测 -> 退出场景模拟 -> 回报率计算', nodes: 3, uses: '3.4k', rating: 4.6 },
  ];

  return (
    <ScrollArea className="h-full p-8">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 pb-20">
        {workflows.map((wf, i) => (
          <div 
            key={i} 
            onClick={onSelect}
            className="group rounded-xl border border-zinc-800 bg-zinc-900/50 hover:bg-zinc-900 hover:border-indigo-500/50 transition-all cursor-pointer overflow-hidden flex flex-col h-[220px]"
          >
            <div className="p-5 flex-1 flex flex-col">
              <div className="flex justify-between items-start mb-4">
                <div className="w-10 h-10 rounded-lg bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center">
                  <GitMerge className="w-5 h-5 text-indigo-400" />
                </div>
                <Badge variant="outline" className="bg-zinc-950 border-zinc-800 text-zinc-400">{wf.nodes} 个节点</Badge>
              </div>
              <h3 className="text-lg font-semibold text-zinc-100 mb-2 group-hover:text-indigo-400 transition-colors">{wf.name}</h3>
              <p className="text-sm text-zinc-400 line-clamp-2 mb-4 flex-1">{wf.desc}</p>
            </div>
            <div className="h-12 border-t border-zinc-800 bg-zinc-950/50 px-5 flex items-center justify-between">
              <div className="flex items-center gap-4 text-sm text-zinc-400">
                <span className="flex items-center gap-1 text-amber-400">★ {wf.rating}</span>
                <span>{wf.uses} 次使用</span>
              </div>
              <ArrowRight className="w-4 h-4 text-zinc-400 group-hover:text-indigo-400 transition-colors" />
            </div>
          </div>
        ))}
      </div>
    </ScrollArea>
  );
}

function WorkflowDetail({ onRun }: { onRun: () => void }) {
  return (
    <div className="flex flex-col h-full">
      <div className="p-8 border-b border-zinc-800 bg-zinc-900/30 shrink-0">
        <div className="max-w-4xl mx-auto flex items-start justify-between">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Badge className="bg-indigo-500/20 text-indigo-400 border-indigo-500/50">稳定版 v2.4</Badge>
              <Badge variant="outline" className="text-emerald-400 border-emerald-500/30">AI 原生架构</Badge>
            </div>
            <h2 className="text-3xl font-bold text-zinc-100 mb-2">BP 深度挖掘工作流</h2>
            <p className="text-zinc-400 max-w-2xl">
              该工作流将多个原子 Skills（解析、搜索、对标、风险评估）固化为标准业务流。采用“左右结构”交互，支持流式看板渲染与持续对话下钻。
            </p>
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
                {[
                  { name: 'BP 智能解析', skill: 'skill_bp_parser', type: 'local' },
                  { name: '竞品联网搜索', skill: 'skill_web_search', type: 'cloud' },
                  { name: '产业图谱匹配', skill: 'skill_industry_mapping', type: 'cloud' },
                  { name: '风险逻辑校验', skill: 'skill_risk_check', type: 'cloud' },
                  { name: '量化打分模型', skill: 'skill_target_scoring', type: 'cloud' },
                  { name: 'OnePage 看板渲染', skill: 'skill_dashboard', type: 'local' },
                ].map((s, i) => (
                  <div key={i} className="flex items-center gap-4 p-3 rounded-xl border border-zinc-800 bg-zinc-900/20">
                    <div className="w-8 h-8 rounded-lg bg-zinc-800 flex items-center justify-center text-xs font-bold text-zinc-500">{i+1}</div>
                    <div className="flex-1">
                      <div className="text-sm font-medium text-zinc-200">{s.name}</div>
                      <div className="text-[10px] font-mono text-zinc-500">{s.skill}</div>
                    </div>
                    <Badge variant="outline" className={s.type === 'local' ? 'text-emerald-400 border-emerald-500/20' : 'text-indigo-400 border-indigo-500/20'}>
                      {s.type === 'local' ? 'LOCAL' : 'CLOUD'}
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
                  沉淀专家经验，固化 BP 审核标准。通过左右协同模式，实现“对话-自动更新看板-一键导出报告”的极简操作路径。
                </p>
              </div>
            </div>
          </div>
        </div>
      </ScrollArea>
    </div>
  );
}

function WorkflowExecution() {
  const [step, setStep] = useState(0);
  const [messages, setMessages] = useState<{ role: 'user' | 'assistant', content: string }[]>([]);
  const [canvasContent, setCanvasContent] = useState<any[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);

  const [followUpInput, setFollowUpInput] = useState('');

  const handleFollowUp = () => {
    if (!followUpInput) return;
    const userMsg = followUpInput;
    setMessages(prev => [...prev, { role: 'user', content: userMsg }]);
    setFollowUpInput('');
    setIsStreaming(true);

    setTimeout(() => {
      if (userMsg.includes('优势') || userMsg.includes('对比')) {
        setMessages(prev => [...prev, { role: 'assistant', content: '正在检索行业数据库与竞品专利布局... 已为您生成该项目与 A 公司的核心技术对比矩阵。' }]);
        setCanvasContent(prev => [...prev, { 
          type: 'competitor', 
          title: '竞品对比矩阵 (Benchmark)', 
          data: [
            { feature: '刻蚀深度', target: '120nm', compA: '110nm', status: 'win' },
            { feature: '良率控制', target: '99.2%', compA: '98.5%', status: 'win' },
            { feature: '维护周期', target: '30天', compA: '45天', status: 'lose' }
          ] 
        }]);
      } else if (userMsg.includes('团队') || userMsg.includes('经验')) {
        setMessages(prev => [...prev, { role: 'assistant', content: '正在核实创始团队背景... 核心成员确实拥有 20 年以上半导体行业经验，曾任职于国际头部设备厂商。' }]);
      } else {
        setMessages(prev => [...prev, { role: 'assistant', content: '我已收到您的提问，正在深度挖掘相关上下文事实并为您更新看板。' }]);
      }
      setIsStreaming(false);
    }, 2000);
  };

  const handleStart = (input: string) => {
    setMessages([{ role: 'user', content: `开始执行工作流：${input}` }]);
    setStep(1);
    setIsStreaming(true);
    
    // Simulate Workflow Steps
    setTimeout(() => {
      setMessages(prev => [...prev, { role: 'assistant', content: '正在启动本地解析引擎，提取 BP 核心要素...' }]);
      setCanvasContent(prev => [...prev, { type: 'overview', title: '项目概览', data: { name: input, stage: 'Pre-A 轮', sector: '半导体设备' } }]);
      setStep(2);
    }, 1500);

    setTimeout(() => {
      setMessages(prev => [...prev, { role: 'assistant', content: '解析完成。正在进行云端产业图谱对标，识别核心零部件环节...' }]);
      setCanvasContent(prev => [...prev, { type: 'tech', title: '核心技术参数', data: ['刻蚀速率: 120nm/min', '均匀性: < 3%', '选择比: > 20:1'] }]);
      setStep(3);
    }, 3500);

    setTimeout(() => {
      setMessages(prev => [...prev, { role: 'assistant', content: '对标完成。正在运行量化打分模型，评估技术领先性与集团协同度...' }]);
      setCanvasContent(prev => [...prev, { type: 'scoring', title: '量化打分', data: { total: 78, enterprise: 45, tech: 25, synergy: 8 } }]);
      setStep(4);
    }, 6000);

    setTimeout(() => {
      setMessages(prev => [...prev, { role: 'assistant', content: '分析已就绪。您可以针对该项目的具体细节进行深度挖掘，例如询问技术壁垒或竞品对比。' }]);
      setIsStreaming(false);
      setStep(5);
    }, 8000);
  };

  return (
    <div className="flex h-full bg-zinc-950 overflow-hidden">
      {/* Left: Chat Control (Brain) */}
      <div className="w-[450px] border-r border-zinc-800 flex flex-col bg-zinc-900/20">
        <div className="p-4 border-b border-zinc-800 bg-zinc-900/50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot className="w-4 h-4 text-indigo-400" />
            <span className="text-sm font-medium text-zinc-200">工作流助手</span>
          </div>
          <Badge variant="outline" className="text-[10px] border-zinc-700 text-zinc-500">ACTIVE</Badge>
        </div>

        <ScrollArea className="flex-1 p-4">
          <div className="space-y-6">
            {step === 0 ? (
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
                    onClick={() => handleStart('半导体刻蚀设备项目')}
                    className="w-full bg-indigo-600 hover:bg-indigo-700"
                  >
                    启动工作流
                  </Button>
                </div>
              </div>
            ) : (
              messages.map((msg, i) => (
                <div key={i} className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
                  <div className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 ${
                    msg.role === 'assistant' ? 'bg-indigo-600/20 border border-indigo-500/30' : 'bg-zinc-800'
                  }`}>
                    {msg.role === 'assistant' ? <Bot className="w-4 h-4 text-indigo-400" /> : <User className="w-4 h-4 text-zinc-400" />}
                  </div>
                  <div className={`p-3 rounded-lg text-sm leading-relaxed ${
                    msg.role === 'assistant' ? 'bg-zinc-900/80 text-zinc-300 border border-zinc-800' : 'bg-indigo-600 text-white'
                  }`}>
                    {msg.content}
                  </div>
                </div>
              ))
            )}
            {isStreaming && (
              <div className="flex gap-3">
                <div className="w-7 h-7 rounded-full bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center shrink-0">
                  <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />
                </div>
                <div className="p-3 rounded-lg bg-zinc-900/80 text-zinc-400 border border-zinc-800 text-sm animate-pulse">
                  正在思考并更新看板...
                </div>
              </div>
            )}
          </div>
        </ScrollArea>

        <div className="p-4 border-t border-zinc-800 bg-zinc-900/50">
          <div className="relative">
            <Input 
              disabled={step === 0 || isStreaming}
              value={followUpInput}
              onChange={(e) => setFollowUpInput(e.target.value)}
              placeholder={step === 0 ? "请先启动工作流..." : "针对分析结果继续提问..."}
              className="bg-zinc-950 border-zinc-800 pr-10"
              onKeyDown={(e) => e.key === 'Enter' && handleFollowUp()}
            />
            <Button 
              size="icon" 
              variant="ghost" 
              className="absolute right-1 top-1 h-8 w-8 text-zinc-500" 
              disabled={step === 0 || isStreaming}
              onClick={handleFollowUp}
            >
              <Send className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </div>

      {/* Right: Streaming Canvas (Artifacts) */}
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
            <div className="h-4 w-px bg-zinc-800 mx-1"></div>
            <Badge className="bg-emerald-500/10 text-emerald-400 border-emerald-500/20">实时同步中</Badge>
          </div>
        </div>

        <ScrollArea className="flex-1">
          <div className="p-8 max-w-4xl mx-auto space-y-8">
            {step === 0 ? (
              <div className="h-[60vh] flex flex-col items-center justify-center text-zinc-600 border-2 border-dashed border-zinc-800 rounded-3xl">
                <LayoutDashboard className="w-12 h-12 mb-4 opacity-20" />
                <p className="text-sm font-mono uppercase tracking-widest">等待工作流启动以渲染结果</p>
              </div>
            ) : (
              <div className="space-y-8 animate-in fade-in duration-1000">
                {canvasContent.map((item, i) => (
                  <div key={i} className="animate-in slide-in-from-bottom-4 duration-500">
                    {item.type === 'overview' && (
                      <div className="p-6 rounded-2xl border border-zinc-800 bg-zinc-900/40 shadow-xl">
                        <div className="flex items-center gap-2 mb-4 text-indigo-400">
                          <Search className="w-4 h-4" />
                          <h4 className="text-sm font-bold uppercase tracking-wider">项目概览</h4>
                        </div>
                        <div className="grid grid-cols-3 gap-6">
                          <div>
                            <div className="text-[10px] text-zinc-500 uppercase mb-1">项目名称</div>
                            <div className="text-lg font-medium text-zinc-100">{item.data.name}</div>
                          </div>
                          <div>
                            <div className="text-[10px] text-zinc-500 uppercase mb-1">融资阶段</div>
                            <div className="text-lg font-medium text-zinc-100">{item.data.stage}</div>
                          </div>
                          <div>
                            <div className="text-[10px] text-zinc-500 uppercase mb-1">所属赛道</div>
                            <div className="text-lg font-medium text-zinc-100">{item.data.sector}</div>
                          </div>
                        </div>
                      </div>
                    )}

                    {item.type === 'tech' && (
                      <div className="p-6 rounded-2xl border border-zinc-800 bg-zinc-900/40 shadow-xl">
                        <div className="flex items-center gap-2 mb-4 text-emerald-400">
                          <Cpu className="w-4 h-4" />
                          <h4 className="text-sm font-bold uppercase tracking-wider">核心技术参数</h4>
                        </div>
                        <div className="grid grid-cols-1 gap-3">
                          {item.data.map((param: string, idx: number) => (
                            <div key={idx} className="flex items-center justify-between p-3 rounded-lg bg-black/40 border border-zinc-800/50">
                              <span className="text-sm text-zinc-400">{param.split(':')[0]}</span>
                              <span className="text-sm font-mono text-emerald-400">{param.split(':')[1]}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {item.type === 'scoring' && (
                      <div className="p-6 rounded-2xl border border-zinc-800 bg-zinc-900/40 shadow-xl">
                        <div className="flex items-center gap-2 mb-6 text-amber-400">
                          <BarChart3 className="w-4 h-4" />
                          <h4 className="text-sm font-bold uppercase tracking-wider">量化评估模型</h4>
                        </div>
                        <div className="flex items-end gap-8">
                          <div className="relative w-32 h-32 flex items-center justify-center">
                            <svg className="w-full h-full -rotate-90">
                              <circle cx="64" cy="64" r="58" fill="none" stroke="currentColor" strokeWidth="8" className="text-zinc-800" />
                              <circle cx="64" cy="64" r="58" fill="none" stroke="currentColor" strokeWidth="8" strokeDasharray="364" strokeDashoffset={364 - (364 * item.data.total) / 100} className="text-indigo-500" strokeLinecap="round" />
                            </svg>
                            <div className="absolute inset-0 flex flex-col items-center justify-center">
                              <span className="text-3xl font-bold text-zinc-100">{item.data.total}</span>
                              <span className="text-[10px] text-zinc-500 uppercase">综合得分</span>
                            </div>
                          </div>
                          <div className="flex-1 grid grid-cols-3 gap-4">
                            <div className="p-3 rounded-xl bg-black/20 border border-zinc-800">
                              <div className="text-[10px] text-zinc-500 uppercase mb-1">企业评价</div>
                              <div className="text-xl font-bold text-zinc-200">{item.data.enterprise}<span className="text-xs text-zinc-600 ml-1">/60</span></div>
                            </div>
                            <div className="p-3 rounded-xl bg-black/20 border border-zinc-800">
                              <div className="text-[10px] text-zinc-500 uppercase mb-1">技术评价</div>
                              <div className="text-xl font-bold text-zinc-200">{item.data.tech}<span className="text-xs text-zinc-600 ml-1">/30</span></div>
                            </div>
                            <div className="p-3 rounded-xl bg-black/20 border border-zinc-800">
                              <div className="text-[10px] text-zinc-500 uppercase mb-1">集团协同</div>
                              <div className="text-xl font-bold text-zinc-200">{item.data.synergy}<span className="text-xs text-zinc-600 ml-1">/10</span></div>
                            </div>
                          </div>
                        </div>
                      </div>
                    )}

                    {item.type === 'competitor' && (
                      <div className="p-6 rounded-2xl border border-zinc-800 bg-zinc-900/40 shadow-xl">
                        <div className="flex items-center gap-2 mb-6 text-indigo-400">
                          <GitMerge className="w-4 h-4" />
                          <h4 className="text-sm font-bold uppercase tracking-wider">{item.title}</h4>
                        </div>
                        <div className="overflow-hidden rounded-xl border border-zinc-800">
                          <table className="w-full text-sm text-left">
                            <thead className="bg-zinc-900/80 text-zinc-500 uppercase text-[10px] tracking-wider">
                              <tr>
                                <th className="px-4 py-3 font-medium">核心维度</th>
                                <th className="px-4 py-3 font-medium">本项目</th>
                                <th className="px-4 py-3 font-medium">A 公司</th>
                                <th className="px-4 py-3 font-medium">对比</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-zinc-800">
                              {item.data.map((row: any, idx: number) => (
                                <tr key={idx} className="bg-black/20">
                                  <td className="px-4 py-3 text-zinc-400">{row.feature}</td>
                                  <td className="px-4 py-3 text-zinc-100 font-mono">{row.target}</td>
                                  <td className="px-4 py-3 text-zinc-400 font-mono">{row.compA}</td>
                                  <td className="px-4 py-3">
                                    <Badge className={row.status === 'win' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-red-500/10 text-red-400'}>
                                      {row.status === 'win' ? '优势' : '劣势'}
                                    </Badge>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
                
                {step === 5 && (
                  <div className="p-6 rounded-2xl border border-red-500/20 bg-red-500/5 animate-in zoom-in-95 duration-500">
                    <div className="flex items-center gap-2 mb-3 text-red-400">
                      <AlertTriangle className="w-4 h-4" />
                      <h4 className="text-sm font-bold uppercase tracking-wider">风险探测 (Red Flags)</h4>
                    </div>
                    <ul className="space-y-2">
                      <li className="text-sm text-zinc-300 flex items-start gap-2">
                        <div className="w-1.5 h-1.5 rounded-full bg-red-500 mt-1.5 shrink-0" />
                        创始团队在核心设计环节专利布局相对薄弱。
                      </li>
                      <li className="text-sm text-zinc-300 flex items-start gap-2">
                        <div className="w-1.5 h-1.5 rounded-full bg-red-500 mt-1.5 shrink-0" />
                        现金流预测显示 Pre-A 轮资金仅能支撑 8 个月研发周期。
                      </li>
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}

function Cpu(props: any) {
  return <svg {...props} xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect width="16" height="16" x="4" y="4" rx="2"/><rect width="6" height="6" x="9" y="9" rx="1"/><path d="M15 2v2"/><path d="M15 20v2"/><path d="M2 15h2"/><path d="M2 9h2"/><path d="M20 15h2"/><path d="M20 9h2"/><path d="M9 2v2"/><path d="M9 20v2"/></svg>
}


// Simple icon fallback
function FileTextIcon(props: any) {
  return <svg {...props} xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/><line x1="16" x2="8" y1="13" y2="13"/><line x1="16" x2="8" y1="17" y2="17"/><line x1="10" x2="8" y1="9" y2="9"/></svg>
}
