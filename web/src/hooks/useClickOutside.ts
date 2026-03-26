import { useEffect, useRef, type RefObject } from 'react';

/**
 * Calls `handler` when a click/touch occurs outside the referenced element.
 * Handler is stored in a ref so callers don't need to memoize it.
 */
export function useClickOutside<T extends HTMLElement>(
  handler: () => void,
  active: boolean = true,
): RefObject<T | null> {
  const ref = useRef<T | null>(null);
  const handlerRef = useRef(handler);
  handlerRef.current = handler;

  useEffect(() => {
    if (!active) return;

    const listener = (e: MouseEvent | TouchEvent) => {
      if (!ref.current || ref.current.contains(e.target as Node)) return;
      handlerRef.current();
    };

    document.addEventListener('mousedown', listener);
    document.addEventListener('touchstart', listener);
    return () => {
      document.removeEventListener('mousedown', listener);
      document.removeEventListener('touchstart', listener);
    };
  }, [active]);

  return ref;
}
