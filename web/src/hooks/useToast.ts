import { useState, useCallback } from 'react';

/**
 * Simple toast hook — shows a message for `duration` ms then clears.
 */
export function useToast(duration = 3000) {
  const [message, setMessage] = useState<string | null>(null);

  const show = useCallback(
    (msg: string) => {
      setMessage(msg);
      setTimeout(() => setMessage(null), duration);
    },
    [duration],
  );

  return { message, show };
}
