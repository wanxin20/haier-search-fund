import React, { useState, useCallback, createContext, useContext, useRef } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from './ui/dialog';
import { Button } from './ui/button';

interface ConfirmOptions {
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  variant?: 'destructive' | 'default';
}

type ConfirmFn = (options: ConfirmOptions) => Promise<boolean>;

const ConfirmContext = createContext<ConfirmFn | null>(null);

export function useConfirm(): ConfirmFn {
  const fn = useContext(ConfirmContext);
  if (!fn) throw new Error('useConfirm must be used within ConfirmDialogProvider');
  return fn;
}

export function ConfirmDialogProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState<ConfirmOptions>({
    title: '',
    description: '',
  });
  const resolveRef = useRef<((value: boolean) => void) | null>(null);

  const confirm = useCallback((opts: ConfirmOptions): Promise<boolean> => {
    setOptions(opts);
    setOpen(true);
    return new Promise<boolean>((resolve) => {
      resolveRef.current = resolve;
    });
  }, []);

  const handleConfirm = () => {
    setOpen(false);
    resolveRef.current?.(true);
  };

  const handleCancel = () => {
    setOpen(false);
    resolveRef.current?.(false);
  };

  return (
    <ConfirmContext value={confirm}>
      {children}
      <Dialog open={open} onOpenChange={(val) => { if (!val) handleCancel(); }}>
        <DialogContent
          showCloseButton={false}
          className="text-zinc-800"
          style={{
            background: '#fff',
            border: '1px solid rgba(77,108,248,0.12)',
            boxShadow: '0 20px 60px rgba(30,45,107,0.15)',
            borderRadius: '1rem',
          }}
        >
          <DialogHeader>
            <DialogTitle className="text-zinc-800">{options.title}</DialogTitle>
            <DialogDescription className="text-zinc-500">
              {options.description}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="bg-zinc-50 border-zinc-200">
            <Button variant="outline" onClick={handleCancel} className="border-zinc-300 text-zinc-600 hover:bg-zinc-100">
              {options.cancelLabel ?? '取消'}
            </Button>
            <Button
              onClick={handleConfirm}
              className={
                options.variant === 'destructive'
                  ? 'bg-red-600 hover:bg-red-700 text-white'
                  : 'bg-indigo-600 hover:bg-indigo-700 text-white'
              }
            >
              {options.confirmLabel ?? '确认'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </ConfirmContext>
  );
}
