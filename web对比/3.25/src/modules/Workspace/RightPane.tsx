import React, { useState } from 'react';
import { Wrench, Code, FileText, BarChart3, Download, Maximize2, RefreshCw, Cpu, TrendingUp, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { BUSINESS_SKILLS } from '../../constants/skills';

export function RightPane() {
  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden">
      <div className="p-4 border-b border-zinc-800 shrink-0 flex items-center justify-between">
        <h2 className="text-lg font-semibold text-zinc-100 flex items-center gap-2">
          <Wrench className="w-5 h-5 text-indigo-400" />
          技能与结果
        </h2>
        <div className="flex gap-2">
          <Button variant="ghost" size="icon" className="h-8 w-8 text-zinc-400 hover:text-zinc-100">
            <RefreshCw className="w-4 h-4" />
          </Button>
          <Button variant="ghost" size="icon" className="h-8 w-8 text-zinc-400 hover:text-zinc-100">
            <Maximize2 className="w-4 h-4" />
          </Button>
        </div>
      </div>

      <Tabs defaultValue="artifacts" className="flex-1 flex flex-col overflow-hidden">
        <div className="px-4 pt-4 shrink-0">
          <TabsList className="w-full grid grid-cols-2 bg-zinc-900 border border-zinc-800">
            <TabsTrigger value="skills" className="text-xs text-zinc-400 hover:text-white transition-colors">推荐技能</TabsTrigger>
            <TabsTrigger value="artifacts" className="text-xs text-zinc-400 hover:text-white transition-colors">产物</TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="skills" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <ScrollArea className="flex-1 -mx-4 px-4">
            <div className="space-y-4">
              <div className="text-xs font-medium text-zinc-400 uppercase tracking-wider mb-2">基于当前上下文推荐</div>
              
              {BUSINESS_SKILLS.slice(0, 4).map((skill, i) => (
                <SkillCard 
                  key={skill.id}
                  name={skill.name} 
                  desc={skill.description}
                  rating={skill.rating}
                  uses={skill.downloads}
                  tags={[skill.category, skill.isLocal ? '本地' : '云端']}
                  active={i === 0}
                  isLocal={skill.isLocal}
                />
              ))}
            </div>
          </ScrollArea>
        </TabsContent>

        <TabsContent value="artifacts" className="flex-1 overflow-hidden flex flex-col mt-0 p-0">
          {/* Artifact Renderer Area */}
          <div className="flex-1 flex flex-col bg-zinc-950">
            <div className="h-10 border-b border-zinc-800 flex items-center justify-between px-4 bg-zinc-900/50">
              <div className="flex items-center gap-2 text-sm text-zinc-300">
                <BarChart3 className="w-4 h-4 text-indigo-400" />
                <span className="font-medium">target_scoring_report.json</span>
              </div>
              <Button variant="ghost" size="sm" className="h-7 text-xs text-zinc-400 hover:text-zinc-100">
                <Download className="w-3 h-3 mr-1.5" />
                同步至 VFS
              </Button>
            </div>
            
            <ScrollArea className="flex-1 p-4">
              <div className="space-y-6">
                {/* Target Scoring Visualization */}
                <div className="p-4 rounded-xl border border-zinc-800 bg-zinc-900/30">
                  <div className="flex items-center justify-between mb-4">
                    <h3 className="text-sm font-medium text-zinc-200">标的量化打分: 半导体设备项目</h3>
                    <Badge className="bg-indigo-500/20 text-indigo-400 border-indigo-500/50">78/100</Badge>
                  </div>
                  
                  <div className="space-y-4">
                    <div className="space-y-1.5">
                      <div className="flex justify-between text-xs text-zinc-400">
                        <span>企业评价 (45/60)</span>
                        <span>75%</span>
                      </div>
                      <div className="h-1.5 w-full bg-zinc-800 rounded-full overflow-hidden">
                        <div className="h-full bg-indigo-500 w-[75%]"></div>
                      </div>
                    </div>
                    
                    <div className="space-y-1.5">
                      <div className="flex justify-between text-xs text-zinc-400">
                        <span>技术评价 (25/30)</span>
                        <span>83%</span>
                      </div>
                      <div className="h-1.5 w-full bg-zinc-800 rounded-full overflow-hidden">
                        <div className="h-full bg-emerald-500 w-[83%]"></div>
                      </div>
                    </div>
                    
                    <div className="space-y-1.5">
                      <div className="flex justify-between text-xs text-zinc-400">
                        <span>集团协同 (8/10)</span>
                        <span>80%</span>
                      </div>
                      <div className="h-1.5 w-full bg-zinc-800 rounded-full overflow-hidden">
                        <div className="h-full bg-amber-500 w-[80%]"></div>
                      </div>
                    </div>
                  </div>

                  <div className="mt-6 grid grid-cols-2 gap-3">
                    <div className="p-2.5 rounded-lg bg-zinc-950 border border-zinc-800 flex flex-col gap-1">
                      <span className="text-[10px] text-zinc-500 uppercase">推荐动作</span>
                      <span className="text-xs text-indigo-400 font-medium">建议复筛</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-zinc-950 border border-zinc-800 flex flex-col gap-1">
                      <span className="text-[10px] text-zinc-500 uppercase">风险等级</span>
                      <span className="text-xs text-amber-400 font-medium">中等 (团队背景)</span>
                    </div>
                  </div>
                </div>

                <div className="p-4 rounded-xl border border-zinc-800 bg-zinc-900/30">
                  <h3 className="text-sm font-medium text-zinc-200 mb-4">产业图谱对标</h3>
                  <div className="space-y-3">
                    <div className="flex items-center gap-3 p-2 rounded-lg bg-zinc-950 border border-zinc-800">
                      <div className="w-8 h-8 rounded bg-indigo-500/10 flex items-center justify-center">
                        <TrendingUp className="w-4 h-4 text-indigo-400" />
                      </div>
                      <div className="flex-1">
                        <div className="text-xs text-zinc-200">核心零部件环节</div>
                        <div className="text-[10px] text-zinc-500">三级细分 - 刻蚀机核心组件</div>
                      </div>
                      <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                    </div>
                    <div className="flex items-center gap-3 p-2 rounded-lg bg-zinc-950 border border-zinc-800">
                      <div className="w-8 h-8 rounded bg-amber-500/10 flex items-center justify-center">
                        <AlertTriangle className="w-4 h-4 text-amber-400" />
                      </div>
                      <div className="flex-1">
                        <div className="text-xs text-zinc-200">海尔产业链协同</div>
                        <div className="text-[10px] text-zinc-500">高度匹配现有供应链</div>
                      </div>
                      <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                    </div>
                  </div>
                </div>

                {/* Simulated Code Editor */}
                <div className="rounded-xl border border-zinc-800 bg-[#1e1e1e] overflow-hidden">
                  <div className="h-8 bg-[#2d2d2d] flex items-center px-3 gap-2">
                    <Code className="w-3 h-3 text-zinc-400" />
                    <span className="text-xs text-zinc-400 font-mono">scoring_logic.py</span>
                  </div>
                  <div className="p-4 font-mono text-xs text-zinc-300 overflow-x-auto">
                    <pre>
<span className="text-pink-400">def</span> <span className="text-blue-400">calculate_score</span>(target_data):
    <span className="text-green-400"># 权重定义</span>
    weights = {"{"}
        <span className="text-amber-300">'enterprise'</span>: <span className="text-blue-400">0.6</span>,
        <span className="text-amber-300">'tech'</span>: <span className="text-blue-400">0.3</span>,
        <span className="text-amber-300">'synergy'</span>: <span className="text-blue-400">0.1</span>
    {"}"}
    
    <span className="text-green-400"># 计算加权总分</span>
    score = (
        target_data[<span className="text-amber-300">'e_score'</span>] * weights[<span className="text-amber-300">'enterprise'</span>] +
        target_data[<span className="text-amber-300">'t_score'</span>] * weights[<span className="text-amber-300">'tech'</span>] +
        target_data[<span className="text-amber-300">'s_score'</span>] * weights[<span className="text-amber-300">'synergy'</span>]
    )
    <span className="text-pink-400">return</span> score
                    </pre>
                  </div>
                </div>
              </div>
            </ScrollArea>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}

interface SkillCardProps {
  name: string;
  desc: string;
  rating: number;
  uses: string;
  tags: string[];
  active?: boolean;
  isLocal?: boolean;
}

const SkillCard: React.FC<SkillCardProps> = ({ name, desc, rating, uses, tags, active, isLocal }) => {
  return (
    <div className={`p-4 rounded-xl border transition-all cursor-pointer ${active ? 'bg-indigo-900/20 border-indigo-500/50 shadow-[0_0_15px_rgba(99,102,241,0.1)]' : 'bg-zinc-900 border-zinc-800 hover:border-zinc-700'}`}>
      <div className="flex justify-between items-start mb-2">
        <div className="flex items-center gap-2">
          {isLocal ? <Cpu className="w-3.5 h-3.5 text-emerald-400" /> : <Code className="w-3.5 h-3.5 text-indigo-400" />}
          <h3 className={`font-medium text-sm ${active ? 'text-indigo-300' : 'text-zinc-200'}`}>{name}</h3>
        </div>
        <div className="flex items-center gap-1 text-xs text-amber-400">
          <span>★</span>
          <span>{rating}</span>
        </div>
      </div>
      <p className="text-xs text-zinc-400 mb-3 line-clamp-2">{desc}</p>
      <div className="flex items-center justify-between">
        <div className="flex gap-1.5">
          {tags.map(tag => (
            <Badge key={tag} variant="secondary" className={`text-[10px] px-1.5 py-0 border ${
              tag === '本地' ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' : 'bg-zinc-800 text-zinc-400 border-transparent'
            }`}>{tag}</Badge>
          ))}
        </div>
        <span className="text-[10px] text-zinc-400">{uses} 次使用</span>
      </div>
    </div>
  );
}

