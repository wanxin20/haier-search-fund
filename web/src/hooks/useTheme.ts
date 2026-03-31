/**
 * useTheme — 固定使用海尔蓝主题。
 */

import { useEffect } from 'react';

export type ThemeId = 'haier';

export function useTheme() {
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', 'haier');
  }, []);

  return { theme: 'haier' as const };
}
