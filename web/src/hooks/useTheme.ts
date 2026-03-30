/**
 * useTheme — manages color theme with localStorage persistence.
 *
 * Applies a data-theme attribute on <html> that activates CSS variable overrides.
 */

import { useCallback, useEffect, useState } from 'react';

export type ThemeId = 'midnight' | 'ocean' | 'forest' | 'ember' | 'light' | 'haier';

export interface ThemeOption {
  id: ThemeId;
  name: string;
  description: string;
  preview: { bg: string; accent: string; text: string };
}

export const THEMES: ThemeOption[] = [
  {
    id: 'midnight',
    name: '午夜',
    description: '默认深色主题，靛蓝色调',
    preview: { bg: '#09090b', accent: '#6366f1', text: '#f4f4f5' },
  },
  {
    id: 'ocean',
    name: '海洋',
    description: '深蓝底色，青色点缀',
    preview: { bg: '#0c1222', accent: '#22d3ee', text: '#e2e8f0' },
  },
  {
    id: 'forest',
    name: '森林',
    description: '深绿底色，翠绿点缀',
    preview: { bg: '#0a1210', accent: '#34d399', text: '#d1d5db' },
  },
  {
    id: 'ember',
    name: '琥珀',
    description: '暖色深底，橙色点缀',
    preview: { bg: '#1a0e0a', accent: '#f59e0b', text: '#e5e5e5' },
  },
  {
    id: 'light',
    name: '明亮',
    description: '浅色主题，适合日间使用',
    preview: { bg: '#ffffff', accent: '#4f46e5', text: '#1f2937' },
  },
  {
    id: 'haier',
    name: '海尔蓝',
    description: '集团蓝鲸设计规范，蓝灰配色',
    preview: { bg: '#f5f8ff', accent: '#4d6cf8', text: '#1e2d6b' },
  },
];

const STORAGE_KEY = 'haier-theme';

function applyTheme(id: ThemeId) {
  document.documentElement.setAttribute('data-theme', id);
}

export function useTheme() {
  const [theme, setThemeState] = useState<ThemeId>(() => {
    const saved = localStorage.getItem(STORAGE_KEY) as ThemeId | null;
    return saved && THEMES.some((t) => t.id === saved) ? saved : 'haier';
  });

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  const setTheme = useCallback((id: ThemeId) => {
    localStorage.setItem(STORAGE_KEY, id);
    setThemeState(id);
  }, []);

  return { theme, setTheme, themes: THEMES };
}
