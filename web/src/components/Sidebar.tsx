import { useState } from 'react';
import { LayoutDashboard, Wrench, GitMerge, Database, Terminal, Settings, X } from 'lucide-react';
import { ModuleType } from '../App';
import { Tooltip, TooltipContent, TooltipTrigger } from './ui/tooltip';
import { Avatar, AvatarFallback, AvatarImage } from './ui/avatar';
import { ThemeSelector } from './ThemeSelector';
import { useAuthContext } from '../contexts/AuthContext';

interface SidebarProps {
  activeModule: ModuleType;
  setActiveModule: (m: ModuleType) => void;
}

export function Sidebar({ activeModule, setActiveModule }: SidebarProps) {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const { user } = useAuthContext();

  const navItems: { id: ModuleType; icon: any; label: string }[] = [
    { id: 'workspace', icon: LayoutDashboard, label: '工作区' },
    { id: 'skills', icon: Wrench, label: '技能中心' },
    { id: 'workflow', icon: GitMerge, label: '工作流' },
    { id: 'data', icon: Database, label: '数据与 VFS' },
    { id: 'console', icon: Terminal, label: '系统控制台' },
  ];

  return (
    <>
      <div className="w-16 hover:w-48 transition-all duration-300 ease-in-out bg-zinc-900 border-r border-zinc-800 flex flex-col items-center py-4 z-50 group overflow-hidden shrink-0">
        <div className="mb-8 flex items-center justify-center w-full">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center shrink-0">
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
                        className={`flex items-center w-full p-2 rounded-lg transition-colors ${
                          isActive
                            ? 'bg-indigo-600/20 text-indigo-400'
                            : 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100'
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

        <div className="mt-auto w-full px-2 flex flex-col gap-2">
          <Tooltip>
            <TooltipTrigger
              render={
                <button
                  onClick={() => setSettingsOpen(true)}
                  className="flex items-center w-full p-2 rounded-lg text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100 transition-colors"
                >
                  <Settings className="w-5 h-5 shrink-0 mx-1" />
                  <span className="ml-4 whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity duration-300 text-sm font-medium">
                    设置
                  </span>
                </button>
              }
            />
            <TooltipContent side="right" className="group-hover:hidden">
              设置
            </TooltipContent>
          </Tooltip>

          <div className="flex items-center w-full p-2 mt-2 border-t border-zinc-800 pt-4">
            <Avatar className="w-8 h-8 shrink-0 mx-1">
              <AvatarFallback>{user?.display_name?.[0] ?? 'U'}</AvatarFallback>
            </Avatar>
            <div className="ml-3 flex flex-col opacity-0 group-hover:opacity-100 transition-opacity duration-300 overflow-hidden">
              <span className="text-sm font-medium text-zinc-200 truncate">{user?.display_name ?? '未登录'}</span>
              <span className="text-xs text-zinc-400 truncate">{user?.role ?? ''}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Settings Panel — slides in from left */}
      {settingsOpen && (
        <div className="fixed inset-0 z-[100] flex">
          {/* Backdrop */}
          <div
            className="absolute inset-0 bg-black/50 backdrop-blur-sm"
            onClick={() => setSettingsOpen(false)}
          />

          {/* Panel */}
          <div className="relative w-80 h-full bg-zinc-900 border-r border-zinc-800 shadow-2xl overflow-y-auto animate-in slide-in-from-left duration-200">
            <div className="flex items-center justify-between p-4 border-b border-zinc-800">
              <h2 className="text-lg font-semibold text-zinc-100">设置</h2>
              <button
                onClick={() => setSettingsOpen(false)}
                className="p-1 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-4 space-y-6">
              <ThemeSelector />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
