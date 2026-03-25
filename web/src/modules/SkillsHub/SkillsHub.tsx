import { useState } from 'react';
import { Search, Plus, Star, Download, Play, CheckCircle2, Terminal, Loader2, Shield, Cpu } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { BUSINESS_SKILLS } from '../../constants/skills';
import { Skill } from '../../types/skills';

export function SkillsHub() {
  const [view, setView] = useState<'discover' | 'builder'>('discover');
  const [selectedSkill, setSelectedSkill] = useState<Skill | null>(BUSINESS_SKILLS[0]);

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 overflow-hidden">
      {/* Header */}
      <div className="h-16 border-b border-zinc-800 flex items-center justify-between px-8 shrink-0 bg-zinc-900/50">
        <div className="flex items-center gap-4">
          <h1 className="text-xl font-semibold text-zinc-100">技能中心</h1>
          <div className="h-6 w-px bg-zinc-800 mx-2"></div>
          <Tabs value={view} onValueChange={(v) => setView(v as any)} className="w-[200px]">
            <TabsList className="grid w-full grid-cols-2 bg-zinc-900 border border-zinc-800">
              <TabsTrigger value="discover" className="text-zinc-400 hover:text-white transition-colors">发现</TabsTrigger>
              <TabsTrigger value="builder" className="text-zinc-400 hover:text-white transition-colors">构建器</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>
        
        {view === 'discover' && (
          <div className="flex items-center gap-4">
            <div className="relative w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-zinc-400" />
              <Input placeholder="搜索技能..." className="pl-9 bg-zinc-900 border-zinc-800 h-9" />
            </div>
            <Button onClick={() => setView('builder')} className="bg-indigo-600 hover:bg-indigo-700 text-white h-9">
              <Plus className="w-4 h-4 mr-2" />
              创建技能
            </Button>
          </div>
        )}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-hidden relative">
        {view === 'discover' ? (
          <DiscoverView 
            selectedSkill={selectedSkill} 
            setSelectedSkill={setSelectedSkill} 
          />
        ) : (
          <BuilderView />
        )}
      </div>
    </div>
  );
}

function DiscoverView({ selectedSkill, setSelectedSkill }: { 
  selectedSkill: Skill | null, 
  setSelectedSkill: (s: Skill) => void 
}) {
  return (
    <div className="flex h-full">
      {/* Main Grid */}
      <ScrollArea className="flex-1 p-8">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-3 gap-6 pb-20">
          {BUSINESS_SKILLS.map((skill) => (
            <div 
              key={skill.id} 
              onClick={() => setSelectedSkill(skill)}
              className={`group rounded-xl border transition-all cursor-pointer overflow-hidden flex flex-col h-[280px] ${
                selectedSkill?.id === skill.id 
                  ? 'bg-zinc-900 border-indigo-500 shadow-[0_0_15px_rgba(99,102,241,0.2)]' 
                  : 'border-zinc-800 bg-zinc-900/50 hover:bg-zinc-900 hover:border-indigo-500/50'
              }`}
            >
              <div className="p-5 flex-1 flex flex-col">
                <div className="flex justify-between items-start mb-4">
                  <div className={`w-12 h-12 rounded-lg flex items-center justify-center border ${
                    skill.isLocal 
                      ? 'bg-emerald-500/10 border-emerald-500/20' 
                      : 'bg-indigo-500/10 border-indigo-500/20'
                  }`}>
                    {skill.isLocal ? (
                      <Cpu className="w-6 h-6 text-emerald-400" />
                    ) : (
                      <Terminal className="w-6 h-6 text-indigo-400" />
                    )}
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Badge variant="outline" className="bg-zinc-950 border-zinc-800 text-zinc-400">{skill.version}</Badge>
                    {skill.isLocal && (
                      <Badge className="bg-emerald-500/20 text-emerald-400 border-emerald-500/50 text-[10px] h-4">LOCAL ONLY</Badge>
                    )}
                  </div>
                </div>
                <h3 className="text-lg font-semibold text-zinc-100 mb-2 group-hover:text-indigo-400 transition-colors">{skill.name}</h3>
                <p className="text-sm text-zinc-400 line-clamp-3 mb-4 flex-1">
                  {skill.description}
                </p>
                <div className="flex flex-wrap gap-2 mt-auto">
                  <Badge variant="secondary" className="bg-indigo-500/10 text-indigo-400 hover:bg-indigo-500/20">{skill.category}</Badge>
                  <Badge variant="secondary" className="bg-zinc-800 text-zinc-400">{skill.team}</Badge>
                </div>
              </div>
              <div className="h-12 border-t border-zinc-800 bg-zinc-950/50 px-5 flex items-center justify-between">
                <div className="flex items-center gap-4 text-sm text-zinc-400">
                  <span className="flex items-center gap-1"><Star className="w-4 h-4 text-amber-400 fill-amber-400" /> {skill.rating}</span>
                  <span className="flex items-center gap-1"><Download className="w-4 h-4" /> {skill.downloads}</span>
                </div>
                <Button variant="ghost" size="sm" className="h-8 text-indigo-400 hover:text-indigo-300 hover:bg-indigo-500/10">
                  添加至工作区
                </Button>
              </div>
            </div>
          ))}
        </div>
      </ScrollArea>

      {/* Detail Sidebar */}
      {selectedSkill && (
        <div className="w-96 border-l border-zinc-800 bg-zinc-900/50 flex flex-col shrink-0">
          <ScrollArea className="flex-1 p-6">
            <div className="flex items-center gap-4 mb-6">
              <div className={`w-16 h-16 rounded-xl flex items-center justify-center shrink-0 border ${
                selectedSkill.isLocal 
                  ? 'bg-emerald-500/10 border-emerald-500/20' 
                  : 'bg-indigo-500/10 border-indigo-500/20'
              }`}>
                {selectedSkill.isLocal ? (
                  <Cpu className="w-8 h-8 text-emerald-400" />
                ) : (
                  <Terminal className="w-8 h-8 text-indigo-400" />
                )}
              </div>
              <div>
                <h2 className="text-xl font-bold text-zinc-100">{selectedSkill.name}</h2>
                <div className="flex items-center gap-2 mt-1 text-sm text-zinc-400">
                  <span>作者：Enterprise AI Team</span>
                  <span>•</span>
                  <span>{selectedSkill.version}</span>
                </div>
              </div>
            </div>

            <div className="space-y-6">
              {selectedSkill.isLocal && (
                <div className="p-4 rounded-xl bg-emerald-500/5 border border-emerald-500/20 flex items-start gap-3">
                  <Shield className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                  <div>
                    <h4 className="text-sm font-semibold text-emerald-400">本地执行技能</h4>
                    <p className="text-xs text-emerald-500/80 mt-1 leading-relaxed">
                      此技能涉及敏感数据处理，将在您的本地 Skill Executor 中运行。数据不会离开您的本地环境。
                    </p>
                  </div>
                </div>
              )}

              <div>
                <h3 className="text-sm font-medium text-zinc-200 mb-2">描述</h3>
                <p className="text-sm text-zinc-400 leading-relaxed">
                  {selectedSkill.description}
                </p>
              </div>

              <div>
                <h3 className="text-sm font-medium text-zinc-200 mb-2">所属团队</h3>
                <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                  <span className="text-sm text-zinc-300">{selectedSkill.team}</span>
                </div>
              </div>

              <div>
                <h3 className="text-sm font-medium text-zinc-200 mb-2">性能指标</h3>
                <div className="grid grid-cols-2 gap-4">
                  <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                    <div className="text-xs text-zinc-500 mb-1">平均耗时</div>
                    <div className="text-lg font-semibold text-zinc-200">1.2s</div>
                  </div>
                  <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                    <div className="text-xs text-zinc-500 mb-1">准确率</div>
                    <div className="text-lg font-semibold text-emerald-400">99.2%</div>
                  </div>
                </div>
              </div>

              <div>
                <h3 className="text-sm font-medium text-zinc-200 mb-2">性能雷达</h3>
                <div className="h-48 rounded-xl border border-zinc-800 bg-zinc-950 flex items-center justify-center relative overflow-hidden">
                  <div className="absolute inset-0 flex items-center justify-center opacity-20">
                    <div className="w-32 h-32 border border-indigo-500 rounded-full"></div>
                    <div className="w-24 h-24 border border-indigo-500 rounded-full absolute"></div>
                    <div className="w-16 h-16 border border-indigo-500 rounded-full absolute"></div>
                    <div className="w-full h-px bg-indigo-500 absolute rotate-45"></div>
                    <div className="w-full h-px bg-indigo-500 absolute -rotate-45"></div>
                    <div className="w-full h-px bg-indigo-500 absolute"></div>
                    <div className="w-px h-full bg-indigo-500 absolute"></div>
                  </div>
                  <div className="relative z-10 text-center">
                    <div className="text-2xl font-bold text-indigo-400">98/100</div>
                    <div className="text-xs text-zinc-400 mt-1">综合评估得分</div>
                  </div>
                </div>
              </div>
            </div>
          </ScrollArea>
          <div className="p-6 border-t border-zinc-800 bg-zinc-950 shrink-0">
            <Button className="w-full bg-indigo-600 hover:bg-indigo-700 text-white h-10">
              添加至工作区
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}


function BuilderView() {
  const [step, setStep] = useState(1);

  return (
    <div className="flex flex-col h-full">
      {/* Wizard Header */}
      <div className="h-20 border-b border-zinc-800 bg-zinc-900/30 flex items-center justify-center px-8 shrink-0">
        <div className="flex items-center w-full max-w-3xl">
          <StepIndicator num={1} label="意图与配置" active={step >= 1} current={step === 1} />
          <div className={`flex-1 h-px mx-4 ${step >= 2 ? 'bg-indigo-500' : 'bg-zinc-800'}`}></div>
          <StepIndicator num={2} label="脚本与逻辑" active={step >= 2} current={step === 2} />
          <div className={`flex-1 h-px mx-4 ${step >= 3 ? 'bg-indigo-500' : 'bg-zinc-800'}`}></div>
          <StepIndicator num={3} label="评估与发布" active={step >= 3} current={step === 3} />
        </div>
      </div>

      {/* Step Content */}
      <div className="flex-1 overflow-hidden relative bg-zinc-950">
        {step === 1 && (
          <ScrollArea className="h-full p-8">
            <div className="max-w-2xl mx-auto space-y-8 pb-20">
              <div>
                <h2 className="text-2xl font-bold text-zinc-100 mb-2">意图与配置</h2>
                <p className="text-zinc-400">定义新技能的核心目的和所需权限。</p>
              </div>
              
              <div className="space-y-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium text-zinc-300">技能名称</label>
                  <Input placeholder="例如：InvoiceParserSkill" className="bg-zinc-900 border-zinc-800 h-10" />
                </div>
                
                <div className="space-y-2">
                  <label className="text-sm font-medium text-zinc-300">系统提示词</label>
                  <textarea 
                    className="w-full bg-zinc-900 border border-zinc-800 rounded-md p-3 text-sm text-zinc-100 min-h-[150px] focus:ring-1 focus:ring-indigo-500 focus:border-indigo-500 outline-none resize-y"
                    placeholder="你是一个解析发票的专家。提取总金额、日期和供应商名称..."
                  />
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium text-zinc-300">挂载 MCP 连接器</label>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="p-3 rounded-lg border border-indigo-500/50 bg-indigo-500/10 flex items-center justify-between cursor-pointer">
                      <span className="text-sm text-indigo-300">企业 ERP</span>
                      <CheckCircle2 className="w-4 h-4 text-indigo-400" />
                    </div>
                    <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-900 flex items-center justify-between cursor-pointer hover:border-zinc-700">
                      <span className="text-sm text-zinc-400">Salesforce CRM</span>
                      <div className="w-4 h-4 rounded-full border border-zinc-600"></div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </ScrollArea>
        )}

        {step === 2 && (
          <div className="flex h-full">
            {/* Web IDE */}
            <div className="flex-1 flex flex-col border-r border-zinc-800">
              <div className="h-10 bg-zinc-900 border-b border-zinc-800 flex items-center px-4">
                <span className="text-xs font-mono text-zinc-400">main.py</span>
              </div>
              <div className="flex-1 bg-[#1e1e1e] p-4 font-mono text-sm text-zinc-300 overflow-auto">
                <pre>
<span className="text-pink-400">def</span> <span className="text-blue-400">execute_skill</span>(context, mcp_client):
    <span className="text-green-400">"""
    Main entry point for the skill.
    """</span>
    <span className="text-pink-400">try</span>:
        <span className="text-green-400"># Parse context</span>
        data = context.get(<span className="text-amber-300">'input_data'</span>)
        
        <span className="text-green-400"># Call ERP MCP</span>
        result = mcp_client.call(<span className="text-amber-300">'erp'</span>, <span className="text-amber-300">'/api/v1/query'</span>, data)
        
        <span className="text-pink-400">return</span> {"{"}
            <span className="text-amber-300">'status'</span>: <span className="text-amber-300">'success'</span>,
            <span className="text-amber-300">'data'</span>: result
        {"}"}
    <span className="text-pink-400">except</span> Exception <span className="text-pink-400">as</span> e:
        <span className="text-pink-400">return</span> {"{"}<span className="text-amber-300">'status'</span>: <span className="text-amber-300">'error'</span>, <span className="text-amber-300">'message'</span>: <span className="text-blue-400">str</span>(e){"}"}
                </pre>
              </div>
            </div>
            {/* Console */}
            <div className="w-96 flex flex-col bg-black">
              <div className="h-10 bg-zinc-900 border-b border-zinc-800 flex items-center px-4 justify-between">
                <span className="text-xs font-mono text-zinc-400">终端</span>
                <Button variant="ghost" size="sm" className="h-6 text-xs text-emerald-400 hover:text-emerald-300 hover:bg-emerald-500/10">
                  <Play className="w-3 h-3 mr-1" /> 运行测试
                </Button>
              </div>
              <div className="flex-1 p-4 font-mono text-xs text-zinc-400 overflow-auto">
                <div>$ python test_runner.py</div>
                <div className="text-emerald-400 mt-2">测试通过: 1/1</div>
                <div className="mt-1">执行时间: 1.2s</div>
              </div>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="flex h-full items-center justify-center p-8">
            <div className="max-w-md w-full p-8 rounded-2xl border border-zinc-800 bg-zinc-900/50 text-center">
              <div className="w-20 h-20 mx-auto rounded-full bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center mb-6 relative">
                <div className="absolute inset-0 rounded-full border-t-2 border-indigo-500 animate-spin"></div>
                <Terminal className="w-8 h-8 text-indigo-400" />
              </div>
              <h2 className="text-2xl font-bold text-zinc-100 mb-2">在沙盒中评估</h2>
              <p className="text-zinc-400 mb-8">正在隔离的 Podman 容器中运行黄金数据集...</p>
              
              <div className="space-y-4 text-left">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-zinc-300 flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" /> 语法检查</span>
                  <span className="text-emerald-400">通过</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-zinc-300 flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" /> MCP 授权测试</span>
                  <span className="text-emerald-400">通过</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-zinc-300 flex items-center gap-2"><Loader2 className="w-4 h-4 text-amber-500 animate-spin" /> 数据集评估 (45/100)</span>
                  <span className="text-amber-400">运行中...</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Wizard Footer */}
      <div className="h-16 border-t border-zinc-800 bg-zinc-900/50 flex items-center justify-between px-8 shrink-0">
        <Button 
          variant="outline" 
          onClick={() => setStep(Math.max(1, step - 1))}
          disabled={step === 1}
          className="border-zinc-700 text-zinc-300 hover:bg-zinc-800 hover:text-white"
        >
          上一步
        </Button>
        <Button 
          onClick={() => setStep(Math.min(3, step + 1))}
          disabled={step === 3}
          className="bg-indigo-600 hover:bg-indigo-700 text-white"
        >
          {step === 2 ? '运行评估' : '下一步'}
        </Button>
      </div>
    </div>
  );
}

function StepIndicator({ num, label, active, current }: { num: number, label: string, active: boolean, current: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold transition-colors ${
        active 
          ? 'bg-indigo-600 text-white shadow-[0_0_10px_rgba(79,70,229,0.5)]' 
          : 'bg-zinc-800 text-zinc-400 border border-zinc-700'
      }`}>
        {num}
      </div>
      <span className={`text-sm font-medium ${current ? 'text-zinc-100' : (active ? 'text-zinc-300' : 'text-zinc-400')}`}>
        {label}
      </span>
    </div>
  );
}
