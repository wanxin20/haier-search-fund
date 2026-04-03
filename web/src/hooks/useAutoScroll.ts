/**
 * useAutoScroll — 智能自动滚动 hook
 *
 * 两种模式:
 * 1. ScrollArea 模式 (默认) — 通过 querySelector 获取 Radix ScrollArea 内部 viewport
 * 2. Element 模式 — 通过 scrollIntoView 滚动到指定元素
 *
 * 智能检测用户是否在底部附近，只有在底部时才自动滚动，避免打断用户向上浏览。
 */
import { useCallback, useEffect, useRef } from 'react';

const NEAR_BOTTOM_THRESHOLD = 150;

/**
 * 将外部依赖数组转化为一个单调递增的数字。
 * 使用 useEffect 确保 ref 变更发生在 commit 阶段（不在 render 期间），
 * 安全兼容 React Strict Mode 和 Concurrent Features。
 */
function useTrigger(deps: unknown[]): number {
  const counterRef = useRef(0);
  const prevRef = useRef<unknown[]>(deps);

  useEffect(() => {
    const changed =
      deps.length !== prevRef.current.length ||
      deps.some((d, i) => d !== prevRef.current[i]);
    if (changed) {
      prevRef.current = deps;
      counterRef.current += 1;
    }
  });

  return counterRef.current;
}

/**
 * ScrollArea 模式 — 用于 MiddlePane 等 Radix ScrollArea 容器
 *
 * 返回一个 ref 绑定到 ScrollArea 外层 div, hook 自动查找内部 viewport 并监听滚动。
 */
export function useScrollAreaAutoScroll(deps: unknown[], enabled = true) {
  const containerRef = useRef<HTMLDivElement>(null);
  const viewportRef = useRef<HTMLElement | null>(null);
  const isNearBottomRef = useRef(true);
  const rafRef = useRef(0);
  const forceNextRef = useRef(false);
  const trigger = useTrigger(deps);

  const getViewport = useCallback(() => {
    if (!viewportRef.current && containerRef.current) {
      viewportRef.current = containerRef.current.querySelector(
        '[data-slot="scroll-area-viewport"]',
      ) as HTMLElement | null;
    }
    return viewportRef.current;
  }, []);

  const handleScroll = useCallback(() => {
    const el = getViewport();
    if (!el) return;
    isNearBottomRef.current =
      el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_BOTTOM_THRESHOLD;
  }, [getViewport]);

  // 监听 viewport 滚动事件 — 只需在 enabled/viewport 变化时重新挂载
  useEffect(() => {
    if (!enabled) return;
    const el = getViewport();
    if (!el) return;
    el.addEventListener('scroll', handleScroll, { passive: true });
    return () => el.removeEventListener('scroll', handleScroll);
  }, [enabled, handleScroll, getViewport]);

  // 强制滚到底部（发送消息时调用）
  const scrollToBottom = useCallback(() => {
    forceNextRef.current = true;
    isNearBottomRef.current = true;
    const el = getViewport();
    if (el) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = requestAnimationFrame(() => {
        el.scrollTop = el.scrollHeight;
      });
    }
  }, [getViewport]);

  // 当依赖变化 + 用户在底部时，rAF 滚动到底
  useEffect(() => {
    if (!enabled) return;
    const force = forceNextRef.current;
    forceNextRef.current = false;
    if (!isNearBottomRef.current && !force) return;
    cancelAnimationFrame(rafRef.current);
    rafRef.current = requestAnimationFrame(() => {
      const el = getViewport();
      if (el) el.scrollTop = el.scrollHeight;
    });
    return () => cancelAnimationFrame(rafRef.current);
  }, [enabled, getViewport, trigger]);

  return { containerRef, scrollToBottom };
}

/**
 * Element 模式 — 用于 Workflow 等简单 scrollIntoView 场景
 *
 * 返回一个 ref 绑定到聊天列表末尾的空 div，依赖变化时自动 scrollIntoView。
 */
export function useElementAutoScroll(deps: unknown[]) {
  const endRef = useRef<HTMLDivElement>(null);
  const rafRef = useRef(0);
  const trigger = useTrigger(deps);

  useEffect(() => {
    cancelAnimationFrame(rafRef.current);
    rafRef.current = requestAnimationFrame(() => {
      endRef.current?.scrollIntoView({ behavior: 'smooth' });
    });
    return () => cancelAnimationFrame(rafRef.current);
  }, [trigger]);

  return endRef;
}
