import { useState, useCallback, useEffect, createContext, useContext, useRef, type ReactNode } from 'react';

type ToastVariant = 'success' | 'error';

type ShowToastFn = (message: string, variant?: ToastVariant) => void;

const ToastContext = createContext<ShowToastFn | null>(null);

export function useGlobalToast(): ShowToastFn {
  const fn = useContext(ToastContext);
  if (!fn) throw new Error('useGlobalToast must be used within GlobalToastProvider');
  return fn;
}

export function GlobalToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ message: string; variant: ToastVariant } | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  const show: ShowToastFn = useCallback((message, variant = 'success') => {
    if (timerRef.current) clearTimeout(timerRef.current);
    setToast({ message, variant });
    timerRef.current = setTimeout(() => setToast(null), 3000);
  }, []);

  useEffect(() => () => { if (timerRef.current) clearTimeout(timerRef.current); }, []);

  return (
    <ToastContext value={show}>
      {children}
      {toast && (
        <div className="fixed top-6 left-1/2 -translate-x-1/2 z-[9999] pointer-events-none">
          <div className={`px-5 py-2.5 rounded-lg text-sm font-medium shadow-lg backdrop-blur-sm ${
            toast.variant === 'error'
              ? 'bg-red-500/90 text-white'
              : 'bg-emerald-500/90 text-white'
          }`}>
            {toast.message}
          </div>
        </div>
      )}
    </ToastContext>
  );
}
