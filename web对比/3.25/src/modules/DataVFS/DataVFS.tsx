import { useState } from 'react';
import { Database, BrainCircuit, BookOpen, Link, Search, CheckCircle2, XCircle, AlertCircle, Trash2 } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';

export function DataVFS() {
  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 overflow-hidden">
      {/* Header */}
      <div className="h-16 border-b border-zinc-800 flex items-center justify-between px-8 shrink-0 bg-zinc-900/50">
        <h1 className="text-xl font-semibold text-zinc-100 flex items-center gap-2">
          <Database className="w-5 h-5 text-indigo-400" />
          数据与 VFS
        </h1>
      </div>

      <Tabs defaultValue="cortex" className="flex-1 flex flex-col overflow-hidden">
        <div className="px-8 pt-6 shrink-0">
          <TabsList className="grid w-full max-w-md grid-cols-3 bg-zinc-900 border border-zinc-800">
            <TabsTrigger value="cortex" className="text-zinc-400 hover:text-white transition-colors">个人记忆</TabsTrigger>
            <TabsTrigger value="wiki" className="text-zinc-400 hover:text-white transition-colors">Wiki 与知识库</TabsTrigger>
            <TabsTrigger value="mcp" className="text-zinc-400 hover:text-white transition-colors">MCP 连接器</TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="cortex" className="flex-1 overflow-hidden flex flex-col mt-0 p-8">
          <div className="flex-1 rounded-xl border border-zinc-800 bg-zinc-900/30 flex flex-col overflow-hidden relative">
            <div className="p-4 border-b border-zinc-800 flex items-center justify-between bg-zinc-900/50">
              <div className="flex items-center gap-2">
                <BrainCircuit className="w-5 h-5 text-indigo-400" />
                <h2 className="font-semibold text-zinc-200">记忆图谱</h2>
              </div>
              <Badge variant="outline" className="bg-zinc-950 border-zinc-800 text-zinc-400">142 个节点</Badge>
            </div>
            
            {/* Simulated Knowledge Graph */}
            <div className="flex-1 relative overflow-hidden flex items-center justify-center">
              <div className="absolute inset-0 opacity-20" style={{ backgroundImage: 'radial-gradient(#4f46e5 1px, transparent 1px)', backgroundSize: '20px 20px' }}></div>
              
              {/* Central Node */}
              <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-16 h-16 rounded-full bg-indigo-600/20 border-2 border-indigo-500 flex items-center justify-center z-10 shadow-[0_0_30px_rgba(99,102,241,0.3)]">
                <span className="text-xs font-bold text-indigo-300">你</span>
              </div>

              {/* Connected Nodes */}
              <MemoryNode x="-120px" y="-80px" label="Python 偏好" type="code" />
              <MemoryNode x="140px" y="-60px" label="财务格式" type="data" />
              <MemoryNode x="-80px" y="100px" label="语气：专业" type="style" />
              <MemoryNode x="100px" y="120px" label="Alpha 项目" type="context" />

              {/* Lines (Simulated) */}
              <svg className="absolute inset-0 w-full h-full pointer-events-none z-0">
                <line x1="50%" y1="50%" x2="calc(50% - 120px)" y2="calc(50% - 80px)" stroke="#4f46e5" strokeWidth="1" strokeOpacity="0.3" />
                <line x1="50%" y1="50%" x2="calc(50% + 140px)" y2="calc(50% - 60px)" stroke="#4f46e5" strokeWidth="1" strokeOpacity="0.3" />
                <line x1="50%" y1="50%" x2="calc(50% - 80px)" y2="calc(50% + 100px)" stroke="#4f46e5" strokeWidth="1" strokeOpacity="0.3" />
                <line x1="50%" y1="50%" x2="calc(50% + 100px)" y2="calc(50% + 120px)" stroke="#4f46e5" strokeWidth="1" strokeOpacity="0.3" />
              </svg>
            </div>

            {/* Detail Drawer (Simulated) */}
            <div className="h-48 border-t border-zinc-800 bg-zinc-950 p-4 shrink-0">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-zinc-100 mb-1">财务格式</h3>
                  <p className="text-sm text-zinc-400 max-w-2xl">
                    "始终将货币格式化为带有两位小数的美元。使用红色表示负差异，绿色表示正差异。首选 ECharts 绘制条形图。"
                  </p>
                  <div className="text-xs text-zinc-400 mt-4">学习于：2025 年 10 月 12 日 • 来源：会话 #A-7721</div>
                </div>
                <Button variant="destructive" size="sm" className="bg-red-900/50 hover:bg-red-900 text-red-400 border border-red-900">
                  <Trash2 className="w-4 h-4 mr-2" />
                  遗忘记忆
                </Button>
              </div>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="wiki" className="flex-1 overflow-hidden flex flex-col mt-0 p-8">
          <div className="flex items-center justify-between mb-6">
            <div className="relative w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-zinc-400" />
              <Input placeholder="搜索知识库..." className="pl-9 bg-zinc-900 border-zinc-800 h-9" />
            </div>
            <Button className="bg-indigo-600 hover:bg-indigo-700 text-white h-9">
              创建条目
            </Button>
          </div>
          <ScrollArea className="flex-1">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 pb-20">
              {[1, 2, 3, 4, 5].map((i) => (
                <div key={i} className="p-5 rounded-xl border border-zinc-800 bg-zinc-900/50 hover:bg-zinc-900 transition-colors cursor-pointer">
                  <div className="flex items-center gap-3 mb-3">
                    <div className="w-8 h-8 rounded bg-indigo-500/10 flex items-center justify-center">
                      <BookOpen className="w-4 h-4 text-indigo-400" />
                    </div>
                    <h3 className="font-medium text-zinc-200">2026 审计指南</h3>
                  </div>
                  <p className="text-sm text-zinc-400 line-clamp-2 mb-4">
                    第一至第四季度财务审计的官方企业指南，包括所需文件和合规性检查清单。
                  </p>
                  <div className="flex items-center justify-between text-xs text-zinc-400">
                    <span>3天前更新</span>
                    <Badge variant="outline" className="bg-zinc-950 border-zinc-800">财务</Badge>
                  </div>
                </div>
              ))}
            </div>
          </ScrollArea>
        </TabsContent>

        <TabsContent value="mcp" className="flex-1 overflow-hidden flex flex-col mt-0 p-8">
          <div className="max-w-4xl mx-auto w-full">
            <h2 className="text-2xl font-bold text-zinc-100 mb-2">企业连接器 (MCP)</h2>
            <p className="text-zinc-400 mb-8">管理外部系统的 OAuth SSO 授权。这些授权允许您的智能体代表您安全地访问企业数据。</p>

            <div className="space-y-4">
              <ConnectorCard 
                name="企业 ERP" 
                desc="SAP S/4HANA - 读取财务分类账和库存的权限。"
                status="connected"
                lastSync="10 分钟前"
              />
              <ConnectorCard 
                name="Jira Cloud" 
                desc="Atlassian - 对项目问题和冲刺的读/写权限。"
                status="connected"
                lastSync="1 小时前"
              />
              <ConnectorCard 
                name="Salesforce CRM" 
                desc="客户数据、潜在客户和机会管道。"
                status="unauthorized"
              />
              <ConnectorCard 
                name="Workday HR" 
                desc="员工目录、组织结构图和休假余额。"
                status="error"
                errorMsg="Token 已过期。请重新授权。"
              />
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}

function MemoryNode({ x, y, label, type }: { x: string, y: string, label: string, type: string }) {
  const colors: Record<string, string> = {
    code: 'bg-emerald-500/20 border-emerald-500 text-emerald-300',
    data: 'bg-blue-500/20 border-blue-500 text-blue-300',
    style: 'bg-pink-500/20 border-pink-500 text-pink-300',
    context: 'bg-amber-500/20 border-amber-500 text-amber-300',
  };

  return (
    <div 
      className={`absolute top-1/2 left-1/2 px-3 py-1.5 rounded-full border text-xs font-medium cursor-pointer hover:scale-105 transition-transform z-10 ${colors[type]}`}
      style={{ transform: `translate(calc(-50% + ${x}), calc(-50% + ${y}))` }}
    >
      {label}
    </div>
  );
}

function ConnectorCard({ name, desc, status, lastSync, errorMsg }: { name: string, desc: string, status: 'connected' | 'unauthorized' | 'error', lastSync?: string, errorMsg?: string }) {
  return (
    <div className="p-5 rounded-xl border border-zinc-800 bg-zinc-900/50 flex items-center justify-between">
      <div className="flex items-start gap-4">
        <div className={`w-12 h-12 rounded-lg flex items-center justify-center shrink-0 ${
          status === 'connected' ? 'bg-emerald-500/10 border border-emerald-500/20' : 
          status === 'error' ? 'bg-red-500/10 border border-red-500/20' : 
          'bg-zinc-800 border border-zinc-700'
        }`}>
          <Link className={`w-6 h-6 ${
            status === 'connected' ? 'text-emerald-400' : 
            status === 'error' ? 'text-red-400' : 
            'text-zinc-400'
          }`} />
        </div>
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h3 className="text-lg font-semibold text-zinc-100">{name}</h3>
            {status === 'connected' && <Badge className="bg-emerald-500/20 text-emerald-400 border-emerald-500/30 hover:bg-emerald-500/20">已连接</Badge>}
            {status === 'unauthorized' && <Badge variant="outline" className="text-zinc-400 border-zinc-700 bg-zinc-900">未授权</Badge>}
            {status === 'error' && <Badge variant="destructive" className="bg-red-500/20 text-red-400 border-red-500/30 hover:bg-red-500/20">错误</Badge>}
          </div>
          <p className="text-sm text-zinc-400 mb-2">{desc}</p>
          {status === 'connected' && <p className="text-xs text-zinc-400">上次同步：{lastSync}</p>}
          {status === 'error' && <p className="text-xs text-red-400 flex items-center gap-1"><AlertCircle className="w-3 h-3" /> {errorMsg}</p>}
        </div>
      </div>
      <div>
        {status === 'connected' ? (
          <Button variant="outline" className="border-zinc-700 text-zinc-300 hover:bg-zinc-800 hover:text-white">
            管理
          </Button>
        ) : (
          <Button className="bg-indigo-600 hover:bg-indigo-700 text-white">
            OAuth SSO 登录
          </Button>
        )}
      </div>
    </div>
  );
}
