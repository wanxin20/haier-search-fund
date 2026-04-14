import { useState } from 'react';
import { LayoutDashboard, Wrench, GitMerge, Database, Plug, Terminal, LogOut, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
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
    { id: 'skills', icon: Wrench, label: '技能中心' },
    { id: 'workflow', icon: GitMerge, label: '工作流' },
    // { id: 'data', icon: Database, label: '数据与 VFS' },
    { id: 'mcp', icon: Plug, label: 'MCP 服务' },
    { id: 'console', icon: Terminal, label: '系统控制台' },
  ];

  const CollapseIcon = expanded ? PanelLeftClose : PanelLeftOpen;

  return (
    <div
      className={`${expanded ? 'w-48' : 'w-16'} transition-all duration-300 ease-in-out flex flex-col items-center py-4 z-50 overflow-hidden shrink-0`}
      style={{ background: 'var(--brand-blue)' }}
    >
      <div className="mb-8 flex items-center justify-center w-full px-2">
        <img
          src="/logo-white.png"
          alt="海尔集团"
          className={`${expanded ? 'h-7' : 'h-6'} w-auto select-none`}
          draggable={false}
        />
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
                  ? 'text-white border-l-[3px] border-white pl-[5px]'
                  : 'text-white/70 hover:text-white hover:bg-white/10 border-l-[3px] border-transparent pl-[5px]'
              }`}
              style={isActive ? { background: 'rgba(255,255,255,0.15)' } : undefined}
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
          className="flex items-center w-full p-2 rounded-lg text-white/70 hover:bg-white/10 hover:text-white transition-colors"
          title={expanded ? '收起侧栏' : '展开侧栏'}
        >
          <CollapseIcon className="w-5 h-5 shrink-0 mx-1" />
          {expanded && <span className="ml-4 whitespace-nowrap text-sm font-medium">收起</span>}
        </button>
      </div>

      <div className="mt-auto w-full px-2">
        <div className="flex items-center w-full p-2 pt-4" style={{ borderTop: '1px solid rgba(255,255,255,0.15)' }}>
          <Avatar className="w-8 h-8 shrink-0 mx-1">
            <AvatarFallback>{user?.display_name?.[0] ?? 'U'}</AvatarFallback>
          </Avatar>
          {expanded && (
            <div className="ml-3 flex-1 flex items-center justify-between overflow-hidden">
              <div className="flex flex-col overflow-hidden">
                <span className="text-sm font-medium text-white truncate">{user?.display_name ?? '未登录'}</span>
                <span className="text-xs text-white/60 truncate">{user?.role ?? ''}</span>
              </div>
              <button
                onClick={logout}
                className="p-1.5 rounded-md text-white/60 hover:text-white hover:bg-white/20 transition-colors shrink-0 ml-1"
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
