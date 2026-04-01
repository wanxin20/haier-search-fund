import { LayoutDashboard, Wrench, GitMerge, Database, Terminal, LogOut } from 'lucide-react';
import { ModuleType } from '../App';
import { Tooltip, TooltipContent, TooltipTrigger } from './ui/tooltip';
import { Avatar, AvatarFallback } from './ui/avatar';
import { useAuthContext } from '../contexts/AuthContext';

interface SidebarProps {
  activeModule: ModuleType;
  setActiveModule: (m: ModuleType) => void;
}

export function Sidebar({ activeModule, setActiveModule }: SidebarProps) {
  const { user, logout } = useAuthContext();

  const navItems: { id: ModuleType; icon: any; label: string }[] = [
    { id: 'workspace', icon: LayoutDashboard, label: '工作区' },
    { id: 'skills', icon: Wrench, label: '技能中心' },
    { id: 'workflow', icon: GitMerge, label: '工作流' },
    { id: 'data', icon: Database, label: '数据与 VFS' },
    { id: 'console', icon: Terminal, label: '系统控制台' },
  ];

  return (
    <div className="w-16 hover:w-48 transition-all duration-300 ease-in-out flex flex-col items-center py-4 z-50 group overflow-hidden shrink-0" style={{ background: 'var(--glass-bg, rgba(255,255,255,0.6))', backdropFilter: 'blur(20px)', WebkitBackdropFilter: 'blur(20px)', boxShadow: '1px 0 0 var(--glass-border, rgba(77,108,248,0.08))' }}>
      <div className="mb-8 flex items-center justify-center w-full">
        <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 shadow-md" style={{ background: 'linear-gradient(135deg, #4d6cf8, #7b93ff)' }}>
          <span className="font-bold text-white text-sm">H</span>
        </div>
        <span className="ml-3 font-semibold text-zinc-100 whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity duration-300">
          Haier Agent
        </span>
      </div>

      <nav className="flex-1 w-full flex flex-col gap-2 px-2" aria-label="主导航">
        {navItems.map((item) => {
          const isActive = activeModule === item.id;
          return (
            <div key={item.id}>
              <Tooltip>
                <TooltipTrigger
                  render={
                    <button
                      onClick={() => setActiveModule(item.id)}
                      aria-label={item.label}
                      aria-current={isActive ? 'page' : undefined}
                      className={`flex items-center w-full p-2 rounded-lg transition-all ${
                        isActive
                          ? 'bg-indigo-600/20 text-indigo-400 border-l-[3px] border-indigo-500 pl-[5px]'
                          : 'text-zinc-400 hover:bg-white/40 hover:text-zinc-100 border-l-[3px] border-transparent pl-[5px]'
                      }`}
                    >
                      <item.icon className="w-5 h-5 shrink-0 mx-1" />
                      <span className="ml-4 whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity duration-300 text-sm font-medium">
                        {item.label}
                      </span>
                    </button>
                  }
                />
                <TooltipContent side="right" className="group-hover:hidden">
                  {item.label}
                </TooltipContent>
              </Tooltip>
            </div>
          );
        })}
      </nav>

      <div className="mt-auto w-full px-2">
        <div className="flex items-center w-full p-2 pt-4" style={{ boxShadow: '0 -1px 0 var(--glass-border, rgba(77,108,248,0.08))' }}>
          <Avatar className="w-8 h-8 shrink-0 mx-1">
            <AvatarFallback>{user?.display_name?.[0] ?? 'U'}</AvatarFallback>
          </Avatar>
          <div className="ml-3 flex-1 flex items-center justify-between opacity-0 group-hover:opacity-100 transition-opacity duration-300 overflow-hidden">
            <div className="flex flex-col overflow-hidden">
              <span className="text-sm font-medium text-zinc-200 truncate">{user?.display_name ?? '未登录'}</span>
              <span className="text-xs text-zinc-400 truncate">{user?.role ?? ''}</span>
            </div>
            <button
              onClick={logout}
              className="p-1.5 rounded-md text-zinc-500 hover:text-red-400 hover:bg-red-500/10 transition-colors shrink-0 ml-1"
              title="退出登录"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
