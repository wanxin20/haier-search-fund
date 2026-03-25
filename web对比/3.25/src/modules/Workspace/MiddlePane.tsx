import { useState } from 'react';
import { Send, Paperclip, Mic, Bot, User, AlertTriangle, Check, X, ChevronRight, ChevronDown, Loader2, FileText } from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';

export function MiddlePane() {
  const [showHITL, setShowHITL] = useState(true);
  const [traceExpanded, setTraceExpanded] = useState(true);

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 relative">
      {/* Header */}
      <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-6 shrink-0 bg-zinc-900/80 backdrop-blur-sm">
        <div className="flex items-center gap-3">
          <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></div>
          <span className="font-medium text-zinc-100">会话 #A-8924</span>
          <Badge variant="outline" className="text-zinc-400 border-zinc-700 bg-zinc-800/50">Gemini 3.1 Pro</Badge>
        </div>
        <div className="flex items-center gap-4 text-sm text-zinc-400">
          <span>延迟: 120ms</span>
          <span>Token数: 1.2k</span>
        </div>
      </div>

      {/* Chat Area */}
      <ScrollArea className="flex-1 p-6">
        <div className="max-w-3xl mx-auto space-y-8 pb-20">
          
          {/* User Message */}
          <div className="flex gap-4">
            <div className="w-8 h-8 rounded-full bg-zinc-800 flex items-center justify-center shrink-0">
              <User className="w-4 h-4 text-zinc-400" />
            </div>
            <div className="flex-1 space-y-2">
              <div className="font-medium text-zinc-200">你</div>
              <div className="text-zinc-300 leading-relaxed">
                分析这份“半导体设备”领域的项目商业计划书 (BP)。
              </div>
              <div className="flex items-center gap-2 p-2 rounded bg-zinc-900 border border-zinc-800 w-fit">
                <FileText className="w-4 h-4 text-indigo-400" />
                <span className="text-xs text-zinc-400">Semiconductor_Equipment_BP.pdf (4.2MB)</span>
              </div>
            </div>
          </div>

          {/* Agentic Trace */}
          <div className="ml-12 border border-zinc-800 rounded-lg bg-zinc-900/50 overflow-hidden">
            <button 
              onClick={() => setTraceExpanded(!traceExpanded)}
              className="w-full flex items-center justify-between p-3 hover:bg-zinc-800/50 transition-colors text-sm text-zinc-400"
            >
              <div className="flex items-center gap-2">
                {traceExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                <span className="font-mono">智能体编排追踪 (4 步)</span>
              </div>
              <span className="text-emerald-400 text-xs">耗时 6.8 秒</span>
            </button>
            
            {traceExpanded && (
              <div className="p-4 border-t border-zinc-800 space-y-3 font-mono text-xs text-zinc-400 bg-black/20">
                <div className="flex items-start gap-3">
                  <Check className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                  <div>
                    <span className="text-emerald-400">[本地技能]</span> skill_bp_intelligence_parser
                    <div className="text-zinc-400 mt-1">Python 引擎解析完成。关键词：刻蚀机、Pre-A轮、海尔产业链协同。</div>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <Check className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                  <div>
                    <span className="text-indigo-400">[云端技能]</span> skill_industry_mapping
                    <div className="text-zinc-400 mt-1">产业图谱对标：三级细分-核心零部件 (高热度赛道)。</div>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <Check className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                  <div>
                    <span className="text-indigo-400">[量化评估]</span> skill_target_scoring
                    <div className="text-zinc-400 mt-1">量化打分模型运行完成。综合得分：78/100。</div>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <Loader2 className="w-4 h-4 text-amber-500 animate-spin shrink-0 mt-0.5" />
                  <div>
                    <span className="text-indigo-400">[报告生成]</span> skill_one_page_dashboard
                    <div className="text-amber-500/80 mt-1">正在本地 Node.js 界面渲染对比看板...</div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Agent Message */}
          <div className="flex gap-4">
            <div className="w-8 h-8 rounded-full bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center shrink-0">
              <Bot className="w-4 h-4 text-indigo-400" />
            </div>
            <div className="flex-1 space-y-4">
              <div className="font-medium text-indigo-300">Manager Agent</div>
              <div className="text-zinc-300 leading-relaxed">
                我已协调 Sourcing Team 完成对该半导体设备项目的初步评估。
                <br/><br/>
                该项目专注于**刻蚀机核心零部件**，处于 Pre-A 轮阶段。系统识别到该项目与**海尔现有供应链**具有高度协同潜力。
                <br/><br/>
                **量化评估结果：**
                <ul className="list-disc ml-5 mt-2 space-y-1 text-sm text-zinc-400">
                  <li>企业评价：45/60（技术领先，但团队背景略单薄）</li>
                  <li>技术评价：25/30</li>
                  <li>集团协同：8/10</li>
                </ul>
                <br/>
                综合得分 **78分**，已触发“建议复筛”预警。我已在右侧面板渲染了实时对比看板。
              </div>
              
              {/* Interactive Business Card */}
              <div className="p-4 rounded-lg border border-zinc-800 bg-zinc-900/80 hover:border-indigo-500/50 transition-colors cursor-pointer group">
                <div className="flex items-center justify-between mb-2">
                  <h4 className="font-medium text-zinc-200 group-hover:text-indigo-400 transition-colors">项目量化评估报告</h4>
                  <Badge className="bg-amber-500/10 text-amber-400 border-amber-500/20">建议复筛</Badge>
                </div>
                <p className="text-sm text-zinc-400 mb-3">点击查看详细的产业图谱对标与风险分析。</p>
                <div className="flex items-center gap-4 text-xs font-mono text-zinc-400">
                  <span>综合得分: 78/100</span>
                  <span className="text-emerald-400">协同度: 高</span>
                  <span className="text-amber-400">风险: 中等</span>
                </div>
              </div>
            </div>
          </div>

          {/* HITL Card */}
          {showHITL && (
            <div className="ml-12 p-5 rounded-xl border border-indigo-500/30 bg-indigo-500/5 relative overflow-hidden">
              <div className="absolute top-0 left-0 w-1 h-full bg-indigo-500"></div>
              <div className="flex items-start gap-4">
                <div className="w-10 h-10 rounded-full bg-indigo-500/20 flex items-center justify-center shrink-0">
                  <FileText className="w-5 h-5 text-indigo-500" />
                </div>
                <div className="flex-1">
                  <h3 className="text-base font-semibold text-indigo-400 mb-1">生成初筛意见书</h3>
                  <p className="text-sm text-zinc-300 mb-4">
                    Reporting Agent 提议基于上述分析自动生成一份 Word 格式的《项目初筛意见书》。
                  </p>
                  <div className="bg-black/40 p-3 rounded-md font-mono text-xs text-zinc-400 mb-4 border border-zinc-800">
                    操作: generate_word_report<br/>
                    模板: standard_screening_v2.docx<br/>
                    输出路径: /local/reports/semiconductor_equipment_screening.docx
                  </div>
                  <div className="flex items-center gap-3">
                    <Button 
                      className="bg-indigo-600 hover:bg-indigo-700 text-white"
                      onClick={() => setShowHITL(false)}
                    >
                      <Check className="w-4 h-4 mr-2" />
                      批准生成
                    </Button>
                    <Button 
                      variant="outline" 
                      className="border-zinc-700 text-zinc-300 hover:bg-zinc-800 hover:text-white"
                      onClick={() => setShowHITL(false)}
                    >
                      <X className="w-4 h-4 mr-2" />
                      忽略
                    </Button>
                  </div>
                </div>
              </div>
            </div>
          )}

        </div>
      </ScrollArea>

      {/* Input Area */}
      <div className="p-4 bg-zinc-950 border-t border-zinc-800 shrink-0">
        <div className="max-w-3xl mx-auto relative">
          <div className={`relative rounded-xl border ${showHITL ? 'border-zinc-800 bg-zinc-900/50 opacity-50' : 'border-zinc-700 bg-zinc-900 focus-within:border-indigo-500 focus-within:ring-1 focus-within:ring-indigo-500'} transition-all shadow-lg`}>
            <textarea 
              disabled={showHITL}
              placeholder={showHITL ? "请先处理上方的请求..." : "发送消息给 Agentic OS..."}
              className="w-full bg-transparent border-0 focus:ring-0 resize-none p-4 text-zinc-100 placeholder:text-zinc-400 min-h-[80px] max-h-[200px] text-sm"
              rows={2}
            />
            <div className="flex items-center justify-between p-2 border-t border-zinc-800/50">
              <div className="flex items-center gap-1">
                <Button disabled={showHITL} variant="ghost" size="icon" className="h-8 w-8 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 rounded-full">
                  <Paperclip className="w-4 h-4" />
                </Button>
                <Button disabled={showHITL} variant="ghost" size="icon" className="h-8 w-8 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 rounded-full">
                  <Mic className="w-4 h-4" />
                </Button>
              </div>
              <Button disabled={showHITL} size="icon" className="h-8 w-8 bg-indigo-600 hover:bg-indigo-700 text-white rounded-full transition-colors">
                <Send className="w-4 h-4" />
              </Button>
            </div>
          </div>
          <div className="text-center mt-2">
            <span className="text-[10px] text-zinc-400 font-mono uppercase tracking-widest">Agentic OS Enterprise v2.4.0</span>
          </div>
        </div>
      </div>
    </div>
  );
}
