/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import { useEffect, type ComponentType } from 'react';
import { Sidebar } from './components/Sidebar';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Workspace } from './modules/Workspace/Workspace';
import { SkillsHub } from './modules/SkillsHub/SkillsHub';
import { Workflow } from './modules/Workflow/Workflow';
import { DataVFS } from './modules/DataVFS/DataVFS';
import { Console } from './modules/Console/Console';
import { McpServices } from './modules/McpServices/McpServices';
import { TooltipProvider } from './components/ui/tooltip';
import { ConfirmDialogProvider } from './components/ConfirmDialog';
import { GlobalToastProvider } from './components/GlobalToast';
import { AuthProvider, useAuthContext } from './contexts/AuthContext';
import { ProjectProvider } from './contexts/ProjectContext';
import { useClientConfig } from './hooks/useClientConfig';
// [云端已禁用] 不再需要登录页
// import Login from './modules/Login/Login';
import { useTheme } from './hooks/useTheme';
import { useModuleRoute, type ModuleType } from './hooks/useModuleRoute';
import { initCloudUrl } from './lib/cloud-api';
import { getHealth } from './lib/api';

export type { ModuleType };

const modules: [ModuleType, ComponentType][] = [
  ['workspace', Workspace],
  ['skills', SkillsHub],
  ['workflow', Workflow],
  ['data', DataVFS],
  ['mcp', McpServices],
  ['console', Console],
];

function AuthGuard({ children }: { children: React.ReactNode }) {
  // [云端已禁用] 登录流失效，跳过所有认证检查直接渲染主界面
  return <>{children}</>;

  // ── 以下为原实现，已整体注释（不可达） ────────────────────────
  // const { loading, authenticated, ssoLogin, startSSORedirect, error } = useAuthContext();
  //
  // if (loading) {
  //   return (
  //     <div
  //       className="flex min-h-screen items-center justify-center text-white"
  //       style={{ background: 'var(--page-bg)' }}
  //     >
  //       <p className="text-white/70">正在检查登录状态...</p>
  //     </div>
  //   );
  // }
  //
  // if (!authenticated) {
  //   return <Login onSSOLogin={ssoLogin} onSSORedirect={startSSORedirect} loading={loading} error={error} />;
  // }
  //
  // return <>{children}</>;
}

function AnnouncementBar() {
  const { logout } = useAuthContext();
  const { announcements } = useClientConfig(logout);

  if (announcements.length === 0) return null;

  return (
    <div
      className="px-4 py-2 text-sm text-white shrink-0"
      style={{ background: 'rgba(255,255,255,0.12)', borderBottom: '1px solid rgba(255,255,255,0.15)' }}
    >
      {announcements[0].title}: {announcements[0].content}
    </div>
  );
}

export default function App() {
  useTheme();
  const [activeModule, setActiveModule] = useModuleRoute();

  // 启动时从 haier_agent 获取云端服务器地址
  useEffect(() => {
    getHealth().then(h => {
      if (h.server_url) initCloudUrl(h.server_url);
    }).catch(() => {});
  }, []);

  return (
    <AuthProvider>
      <TooltipProvider>
        <ConfirmDialogProvider>
          <GlobalToastProvider>
          <AuthGuard>
          <ProjectProvider>
            <div className="flex h-screen w-full overflow-hidden font-sans" style={{ background: 'var(--page-bg)' }}>
              <Sidebar activeModule={activeModule} setActiveModule={setActiveModule} />
              <ErrorBoundary>
                <main className="flex-1 flex flex-col overflow-hidden relative">
                  <AnnouncementBar />
                  {modules.map(([key, Module]) => {
                    const isWorkspace = key === 'workspace';
                    return (
                      <div
                        key={key}
                        className="flex-1 flex flex-col overflow-hidden"
                        style={{
                          display: activeModule === key ? 'flex' : 'none',
                          padding: isWorkspace ? 0 : '16px',
                        }}
                      >
                        {isWorkspace ? (
                          <Module />
                        ) : (
                          <div
                            className="flex-1 flex flex-col overflow-hidden rounded-2xl"
                            style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}
                          >
                            <Module />
                          </div>
                        )}
                      </div>
                    );
                  })}
                </main>
              </ErrorBoundary>
            </div>
          </ProjectProvider>
          </AuthGuard>
          </GlobalToastProvider>
        </ConfirmDialogProvider>
      </TooltipProvider>
    </AuthProvider>
  );
}
