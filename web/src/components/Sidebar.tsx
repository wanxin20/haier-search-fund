import { useState } from 'react';
import { LayoutDashboard, Wrench, GitMerge, Plug, Terminal, LogOut, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { ModuleType } from '../App';
import { Avatar, AvatarFallback } from './ui/avatar';
import { useAuthContext } from '../contexts/AuthContext';

interface SidebarProps {
  activeModule: ModuleType;
  setActiveModule: (m: ModuleType) => void;
}

export function Sidebar({ activeModule, setActiveModule }: SidebarProps) {
  const { user, logout } = useAuthContext();
  const [expanded, setExpanded] = useState(true);

  const navItems: { id: ModuleType; icon: LucideIcon; label: string }[] = [
    { id: 'workspace', icon: LayoutDashboard, label: '工作区' },
    // [云端已禁用] 以下三个模块均主要围绕云端搭建，禁用云端后核心功能失效：
    //   - 技能中心：云端技能市场浏览/安装/审核；本地技能由 Agent 对话自动发现调用
    //   - 工作流：云端工作流列表/保存/更新/删除（本地仅有 replayWorkflow 执行）
    //   - MCP 服务：从云端拉取推荐 MCP 列表供安装；本地 mcp_servers.json 可手动编辑
    // 路由组件仍保留在 App.tsx 以备将来改造为纯本地视图。
    // { id: 'skills', icon: Wrench, label: '技能中心' },
    // { id: 'workflow', icon: GitMerge, label: '工作流' },
    // { id: 'data', icon: Database, label: '数据与 VFS' },
    // { id: 'mcp', icon: Plug, label: 'MCP 服务' },
    { id: 'console', icon: Terminal, label: '系统控制台' },
  ];

  const CollapseIcon = expanded ? PanelLeftClose : PanelLeftOpen;

  return (
    <div
      className={`${expanded ? 'w-48' : 'w-16'} transition-all duration-300 ease-in-out flex flex-col items-center py-4 z-50 overflow-hidden shrink-0`}
      style={{
        background: 'var(--page-bg)',
        borderRight: '1px solid rgba(15, 23, 42, 0.08)',
      }}
    >
      <div className="mb-8 flex items-center justify-center w-full px-2">
        <span
          className={`${expanded ? 'text-xl' : 'text-sm'} font-bold text-slate-800 tracking-wider select-none`}
        >
          newclaw
        </span>
      </div>

      <nav className="flex-1 w-full flex flex-col gap-2 px-2" aria-label="主导航">
        {navItems.map((item) => {
          const isActive = activeModule === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActiveModule(item.id)}
              aria-label={item.label}
              aria-current={isActive ? 'page' : undefined}
              className={`flex items-center w-full p-2 rounded-lg transition-all ${
                isActive
                  ? 'text-slate-900 border-l-[3px] border-cyan-700 pl-[5px]'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-900/5 border-l-[3px] border-transparent pl-[5px]'
              }`}
              style={isActive ? { background: 'rgba(15, 23, 42, 0.06)' } : undefined}
            >
              <item.icon className="w-5 h-5 shrink-0 mx-1" />
              {expanded && (
                <span className="ml-4 whitespace-nowrap text-sm font-medium">
                  {item.label}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="w-full px-2 mb-2">
        <button
          onClick={() => setExpanded(prev => !prev)}
          className="flex items-center w-full p-2 rounded-lg text-slate-600 hover:bg-slate-900/5 hover:text-slate-900 transition-colors"
          title={expanded ? '收起侧栏' : '展开侧栏'}
        >
          <CollapseIcon className="w-5 h-5 shrink-0 mx-1" />
          {expanded && <span className="ml-4 whitespace-nowrap text-sm font-medium">收起</span>}
        </button>
      </div>

      <div className="mt-auto w-full px-2">
        <div className="flex items-center w-full p-2 pt-4" style={{ borderTop: '1px solid rgba(15, 23, 42, 0.08)' }}>
          <Avatar className="w-8 h-8 shrink-0 mx-1">
            <AvatarFallback>{user?.display_name?.[0] ?? 'U'}</AvatarFallback>
          </Avatar>
          {expanded && (
            <div className="ml-3 flex-1 flex items-center justify-between overflow-hidden">
              <div className="flex flex-col overflow-hidden">
                <span className="text-sm font-medium text-slate-800 truncate">{user?.display_name ?? '未登录'}</span>
                <span className="text-xs text-slate-500 truncate">{user?.role ?? ''}</span>
              </div>
              <button
                onClick={logout}
                className="p-1.5 rounded-md text-slate-500 hover:text-slate-900 hover:bg-slate-900/10 transition-colors shrink-0 ml-1"
                title="退出登录"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
