import { useState, useCallback, useEffect, createContext, useContext, useRef, type ReactNode } from 'react';
import { CheckCircle2, XCircle, AlertCircle, Info } from 'lucide-react';

type ToastVariant = 'success' | 'error' | 'warning' | 'info';

type ShowToastFn = (message: string, variant?: ToastVariant) => void;

const ToastContext = createContext<ShowToastFn | null>(null);

export function useGlobalToast(): ShowToastFn {
  const fn = useContext(ToastContext);
  if (!fn) throw new Error('useGlobalToast must be used within GlobalToastProvider');
  return fn;
}

// 对齐 Ant Design `message` 样式：白底圆角 + 填充彩色小图标 + 柔阴影
const VARIANT_CONFIG: Record<ToastVariant, { color: string; Icon: typeof CheckCircle2 }> = {
  success: { color: 'text-emerald-500', Icon: CheckCircle2 },
  error:   { color: 'text-rose-500',    Icon: XCircle },
  warning: { color: 'text-amber-500',   Icon: AlertCircle },
  info:    { color: 'text-indigo-500',  Icon: Info },
};

export function GlobalToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ message: string; variant: ToastVariant } | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  const show: ShowToastFn = useCallback((message, variant = 'success') => {
    if (timerRef.current) clearTimeout(timerRef.current);
    setToast({ message, variant });
    timerRef.current = setTimeout(() => setToast(null), 3000);
  }, []);

  useEffect(() => () => { if (timerRef.current) clearTimeout(timerRef.current); }, []);

  const cfg = toast ? VARIANT_CONFIG[toast.variant] : null;

  return (
    <ToastContext value={show}>
      {children}
      {toast && cfg && (
        <div className="fixed top-6 left-1/2 -translate-x-1/2 z-[9999] pointer-events-none animate-in fade-in slide-in-from-top-2 duration-200">
          <div
            className="flex items-center gap-3 px-5 py-3.5 rounded-xl bg-white shadow-[0_10px_30px_0_rgba(0,0,0,0.1),0_6px_12px_-4px_rgba(0,0,0,0.14),0_16px_40px_12px_rgba(0,0,0,0.06)]"
            role="alert"
          >
            <cfg.Icon className={`w-6 h-6 shrink-0 ${cfg.color}`} fill="currentColor" fillOpacity={0.15} />
            <span className="text-base font-medium text-zinc-800 whitespace-nowrap">{toast.message}</span>
          </div>
        </div>
      )}
    </ToastContext>
  );
}
