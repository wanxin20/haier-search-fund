import { useCallback, useEffect, useState } from 'react';

export type ModuleType = 'workspace' | 'skills' | 'workflow' | 'data' | 'mcp' | 'console';

const MODULES: readonly ModuleType[] = ['workspace', 'skills', 'workflow', 'data', 'mcp', 'console'];
const DEFAULT_MODULE: ModuleType = 'workspace';

function pathToModule(pathname: string): ModuleType {
  for (const m of MODULES) {
    if (pathname === `/${m}` || pathname.startsWith(`/${m}/`)) return m;
  }
  return DEFAULT_MODULE;
}

/** 零依赖路由：pathname ⇄ ModuleType，刷新不丢当前 Tab。
 *  返回 `[activeModule, setActiveModule]`，API 与 useState 一致。 */
export function useModuleRoute(): [ModuleType, (m: ModuleType) => void] {
  const [activeModule, setActiveModuleRaw] = useState<ModuleType>(
    () => pathToModule(window.location.pathname),
  );

  useEffect(() => {
    const p = window.location.pathname;
    // 根路径用 replaceState 规范化，避免 Back 卡在 `/`
    if (p === '/' || p === '/index.html') {
      window.history.replaceState(null, '', `/${DEFAULT_MODULE}`);
    }
    const onPop = () => setActiveModuleRaw(pathToModule(window.location.pathname));
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const setActiveModule = useCallback((m: ModuleType) => {
    if (pathToModule(window.location.pathname) !== m) {
      window.history.pushState(null, '', `/${m}`);
    }
    setActiveModuleRaw(m);
  }, []);

  return [activeModule, setActiveModule];
}
