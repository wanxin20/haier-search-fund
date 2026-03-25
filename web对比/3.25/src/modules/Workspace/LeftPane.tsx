import React, { useState } from 'react';
import { FileText, Folder, CheckSquare, Search, Database, BrainCircuit, Activity, BookOpen, Clock } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';

export function LeftPane() {
  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden">
      <div className="p-4 border-b border-zinc-800 shrink-0">
        <h2 className="text-lg font-semibold text-zinc-100 flex items-center gap-2">
          <Database className="w-5 h-5 text-indigo-400" />
          上下文与数据
        </h2>
      </div>

      <Tabs defaultValue="files" className="flex-1 flex flex-col overflow-hidden">
        <div className="px-4 pt-4 shrink-0">
          <TabsList className="w-full grid grid-cols-3 bg-zinc-900 border border-zinc-800">
            <TabsTrigger value="files" className="text-xs text-zinc-400 hover:text-white transition-colors">VFS</TabsTrigger>
            <TabsTrigger value="mcp" className="text-xs text-zinc-400 hover:text-white transition-colors">MCP</TabsTrigger>
            <TabsTrigger value="context" className="text-xs text-zinc-400 hover:text-white transition-colors">上下文</TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="files" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <div className="relative mb-4 shrink-0">
            <Search className="absolute left-2 top-2.5 h-4 w-4 text-zinc-400" />
            <Input placeholder="搜索文件..." className="pl-8 bg-zinc-900 border-zinc-800 text-sm h-9" />
          </div>
          <ScrollArea className="flex-1 -mx-4 px-4">
            <div className="space-y-1">
              <FileTreeItem name="Financial_Q3_2025.xlsx" icon={FileText} checked />
              <FileTreeItem name="Project_Alpha_Specs.pdf" icon={FileText} />
              <FileTreeItem name="Marketing_Assets" icon={Folder} isFolder>
                <FileTreeItem name="Campaign_Brief.docx" icon={FileText} />
                <FileTreeItem name="Logo_Pack.zip" icon={FileText} />
              </FileTreeItem>
              <FileTreeItem name="Q4_Forecast_Model.py" icon={FileText} checked />
            </div>
          </ScrollArea>
        </TabsContent>

        <TabsContent value="mcp" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <ScrollArea className="flex-1 -mx-4 px-4">
            <div className="space-y-3">
              <MCPItem name="企业 ERP" status="connected" desc="SAP S/4HANA" checked />
              <MCPItem name="Jira Cloud" status="connected" desc="问题追踪" checked />
              <MCPItem name="Salesforce CRM" status="unauthorized" desc="客户数据" />
              <MCPItem name="HR 系统" status="error" desc="Workday" />
            </div>
          </ScrollArea>
        </TabsContent>

        <TabsContent value="context" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <ScrollArea className="flex-1 -mx-4 px-4">
            <div className="space-y-6">
              <div className="space-y-2">
                <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
                  <BrainCircuit className="w-4 h-4" /> 个人记忆 (Cortex)
                </h3>
                <div className="bg-zinc-900 rounded-lg p-3 border border-zinc-800 text-sm text-zinc-300">
                  <p className="mb-2">活跃记忆：142</p>
                  <div className="flex flex-wrap gap-2">
                    <Badge variant="secondary" className="bg-indigo-500/10 text-indigo-400 hover:bg-indigo-500/20">Python 偏好</Badge>
                    <Badge variant="secondary" className="bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20">财务格式</Badge>
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
                  <BookOpen className="w-4 h-4" /> 活跃 Wiki
                </h3>
                <div className="bg-zinc-900 rounded-lg p-3 border border-zinc-800 text-sm text-zinc-300">
                  <div className="flex items-center gap-2 mb-1">
                    <CheckSquare className="w-4 h-4 text-emerald-500" />
                    <span>2026 审计指南</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <CheckSquare className="w-4 h-4 text-emerald-500" />
                    <span>Q1 OKR 定义</span>
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
                  <Activity className="w-4 h-4" /> 资源使用情况
                </h3>
                <div className="bg-zinc-900 rounded-lg p-3 border border-zinc-800 text-sm text-zinc-300 space-y-3">
                  <div>
                    <div className="flex justify-between mb-1 text-xs">
                      <span>会话 Token</span>
                      <span className="text-indigo-400">45,230 / 128K</span>
                    </div>
                    <div className="h-1.5 bg-zinc-800 rounded-full overflow-hidden">
                      <div className="h-full bg-indigo-500 w-[35%]"></div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 text-xs">
                    <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></div>
                    <span>沙盒：2 个活跃工作节点</span>
                  </div>
                </div>
              </div>
            </div>
          </ScrollArea>
        </TabsContent>
      </Tabs>
    </div>
  );
}

function FileTreeItem({ name, icon: Icon, isFolder, children, checked }: { name: string, icon: any, isFolder?: boolean, children?: React.ReactNode, checked?: boolean }) {
  return (
    <div className="flex flex-col">
      <div className="flex items-center gap-2 py-1.5 px-2 hover:bg-zinc-800/50 rounded-md cursor-pointer group">
        <div className={`w-4 h-4 rounded border flex items-center justify-center shrink-0 ${checked ? 'bg-indigo-600 border-indigo-600' : 'border-zinc-600 group-hover:border-zinc-400'}`}>
          {checked && <CheckSquare className="w-3 h-3 text-white" />}
        </div>
        <Icon className={`w-4 h-4 shrink-0 ${isFolder ? 'text-amber-400' : 'text-zinc-400'}`} />
        <span className="text-sm text-zinc-300 truncate">{name}</span>
      </div>
      {children && (
        <div className="ml-6 pl-2 border-l border-zinc-800 flex flex-col gap-1 mt-1">
          {children}
        </div>
      )}
    </div>
  );
}

function MCPItem({ name, status, desc, checked }: { name: string, status: 'connected' | 'unauthorized' | 'error', desc: string, checked?: boolean }) {
  const statusColors = {
    connected: 'bg-emerald-500',
    unauthorized: 'bg-zinc-500',
    error: 'bg-red-500'
  };

  return (
    <div className={`p-3 rounded-lg border flex items-start gap-3 transition-colors ${checked ? 'bg-indigo-900/20 border-indigo-500/30' : 'bg-zinc-900 border-zinc-800 hover:border-zinc-700'}`}>
      <div className={`mt-0.5 w-4 h-4 rounded border flex items-center justify-center shrink-0 ${checked ? 'bg-indigo-600 border-indigo-600' : 'border-zinc-600'}`}>
        {checked && <CheckSquare className="w-3 h-3 text-white" />}
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between mb-1">
          <span className={`text-sm font-medium truncate ${status === 'unauthorized' ? 'text-zinc-400' : 'text-zinc-200'}`}>{name}</span>
          <div className="flex items-center gap-1.5 shrink-0">
            <div className={`w-2 h-2 rounded-full ${statusColors[status]}`}></div>
          </div>
        </div>
        <p className="text-xs text-zinc-400 truncate">{desc}</p>
        {status === 'unauthorized' && (
          <button className="text-xs text-indigo-400 hover:text-indigo-300 mt-2 font-medium">
            通过 SSO 授权 &rarr;
          </button>
        )}
      </div>
    </div>
  );
}
