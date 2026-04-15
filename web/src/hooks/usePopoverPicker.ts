/**
 * usePopoverPicker — 可搜索弹出选择器的通用状态管理。
 *
 * 将 open/close/fetch/search/filter 逻辑封装为一个 hook，
 * 消除文件选择器和技能选择器之间的重复状态代码。
 */

import { useState, useCallback, useMemo, useEffect, useRef } from 'react';

export interface PopoverPickerState<T> {
  isOpen: boolean;
  items: T[];
  loading: boolean;
  search: string;
  error: string | null;
  /** 按 search 过滤后的结果 */
  filtered: T[];
  setSearch: (q: string) => void;
  /** 打开选择器并触发数据加载 */
  open: () => void;
  /** 关闭选择器并重置搜索 */
  close: () => void;
}

/**
 * @param fetcher  加载数据的异步函数
 * @param nameOf   从 item 中提取用于搜索匹配的字符串
 * @param onOtherClose  打开本选择器时关闭其他选择器的回调
 * @param options.preload  true: 组件挂载时就预取并缓存，open 不再触发网络请求；
 *                         false(默认): 每次 open 都拉一次，适合列表变化频繁的场景
 */
export function usePopoverPicker<T>(
  fetcher: () => Promise<T[]>,
  nameOf: (item: T) => string,
  onOtherClose?: () => void,
  options?: { preload?: boolean },
): PopoverPickerState<T> {
  const preload = options?.preload ?? false;
  const [isOpen, setIsOpen] = useState(false);
  const [items, setItems] = useState<T[]>([]);
  // 预取模式下，组件一挂载就开始加载，UI 直接显示 loading 态更自然
  const [loading, setLoading] = useState(preload);
  const [search, setSearch] = useState('');
  const [error, setError] = useState<string | null>(null);
  // 预取是否已成功完成 —— 失败时允许 open 回退到按需加载
  const loadedRef = useRef(false);

  const close = useCallback(() => {
    setIsOpen(false);
    setSearch('');
    setError(null);
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetcher();
      setItems(data);
      loadedRef.current = true;
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败');
      loadedRef.current = false;
    } finally {
      setLoading(false);
    }
  }, [fetcher]);

  // 预取：挂载时或 fetcher 引用变化时触发；关闭预取的选择器不受影响
  useEffect(() => {
    if (!preload) return;
    loadedRef.current = false;
    load();
  }, [preload, load]);

  const open = useCallback(async () => {
    onOtherClose?.();
    setIsOpen(true);
    // 预取模式：已有缓存直接展示；预取失败（loadedRef 未置位）时兜底补拉一次
    if (preload) {
      if (!loadedRef.current && !loading) await load();
      return;
    }
    await load();
  }, [load, preload, loading, onOtherClose]);

  const filtered = useMemo(() => {
    if (!search) return items;
    const q = search.toLowerCase();
    return items.filter(item => nameOf(item).toLowerCase().includes(q));
  }, [items, search, nameOf]);

  return { isOpen, items, loading, search, error, filtered, setSearch, open, close };
}
