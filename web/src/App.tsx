/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import { useState } from 'react';
import { Sidebar } from './components/Sidebar';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Workspace } from './modules/Workspace/Workspace';
import { SkillsHub } from './modules/SkillsHub/SkillsHub';
import { Workflow } from './modules/Workflow/Workflow';
import { DataVFS } from './modules/DataVFS/DataVFS';
import { Console } from './modules/Console/Console';
import { TooltipProvider } from './components/ui/tooltip';
import { ConfirmDialogProvider } from './components/ConfirmDialog';

export type ModuleType = 'workspace' | 'skills' | 'workflow' | 'data' | 'console';

export default function App() {
  const [activeModule, setActiveModule] = useState<ModuleType>('workspace');

  return (
    <TooltipProvider>
      <ConfirmDialogProvider>
        <div className="flex h-screen w-full bg-zinc-950 text-zinc-50 overflow-hidden font-sans">
          {/* Global Slim Navigation */}
          <Sidebar activeModule={activeModule} setActiveModule={setActiveModule} />

          {/* Main Content Area */}
          <ErrorBoundary>
            <main className="flex-1 flex flex-col overflow-hidden relative">
              <div className="flex-1 flex flex-col overflow-hidden" style={{ display: activeModule === 'workspace' ? 'flex' : 'none' }}>
                <Workspace />
              </div>
              <div className="flex-1 flex flex-col overflow-hidden" style={{ display: activeModule === 'skills' ? 'flex' : 'none' }}>
                <SkillsHub />
              </div>
              <div className="flex-1 flex flex-col overflow-hidden" style={{ display: activeModule === 'workflow' ? 'flex' : 'none' }}>
                <Workflow />
              </div>
              <div className="flex-1 flex flex-col overflow-hidden" style={{ display: activeModule === 'data' ? 'flex' : 'none' }}>
                <DataVFS />
              </div>
              <div className="flex-1 flex flex-col overflow-hidden" style={{ display: activeModule === 'console' ? 'flex' : 'none' }}>
                <Console />
              </div>
            </main>
          </ErrorBoundary>
        </div>
      </ConfirmDialogProvider>
    </TooltipProvider>
  );
}
