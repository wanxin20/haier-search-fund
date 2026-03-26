/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import { useState, type ComponentType } from 'react';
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

const modules: [ModuleType, ComponentType][] = [
  ['workspace', Workspace],
  ['skills', SkillsHub],
  ['workflow', Workflow],
  ['data', DataVFS],
  ['console', Console],
];

export default function App() {
  const [activeModule, setActiveModule] = useState<ModuleType>('workspace');

  return (
    <TooltipProvider>
      <ConfirmDialogProvider>
        <div className="flex h-screen w-full bg-zinc-950 text-zinc-50 overflow-hidden font-sans">
          <Sidebar activeModule={activeModule} setActiveModule={setActiveModule} />

          <ErrorBoundary>
            <main className="flex-1 flex flex-col overflow-hidden relative">
              {modules.map(([key, Module]) => (
                <div key={key} className="flex-1 flex flex-col overflow-hidden" style={{ display: activeModule === key ? 'flex' : 'none' }}>
                  <Module />
                </div>
              ))}
            </main>
          </ErrorBoundary>
        </div>
      </ConfirmDialogProvider>
    </TooltipProvider>
  );
}
