/**
 * usePopoverPicker — 可搜索弹出选择器的通用状态管理。
 *
 * 将 open/close/fetch/search/filter 逻辑封装为一个 hook，
 * 消除文件选择器和技能选择器之间的重复状态代码。
 */

import { useState, useCallback, useMemo } from 'react';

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
 * @param fetcher  打开时调用的异步数据获取函数
 * @param nameOf   从 item 中提取用于搜索匹配的字符串
 * @param onOtherClose  打开本选择器时关闭其他选择器的回调
 */
export function usePopoverPicker<T>(
  fetcher: () => Promise<T[]>,
  nameOf: (item: T) => string,
  onOtherClose?: () => void,
): PopoverPickerState<T> {
  const [isOpen, setIsOpen] = useState(false);
  const [items, setItems] = useState<T[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [error, setError] = useState<string | null>(null);

  const close = useCallback(() => {
    setIsOpen(false);
    setSearch('');
    setError(null);
  }, []);

  const open = useCallback(async () => {
    onOtherClose?.();
    setIsOpen(true);
    setLoading(true);
    setError(null);
    try {
      const data = await fetcher();
      setItems(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      setLoading(false);
    }
  }, [fetcher, onOtherClose]);

  const filtered = useMemo(() => {
    if (!search) return items;
    const q = search.toLowerCase();
    return items.filter(item => nameOf(item).toLowerCase().includes(q));
  }, [items, search, nameOf]);

  return { isOpen, items, loading, search, error, filtered, setSearch, open, close };
}
