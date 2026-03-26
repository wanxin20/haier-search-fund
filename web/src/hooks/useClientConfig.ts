import { useState, useEffect, useRef } from 'react';
import { getClientConfig, type ClientConfig } from '../lib/cloud-api';

const POLL_INTERVAL = 5 * 60 * 1000; // 5 minutes

export function useClientConfig(onForceLogout: () => void) {
  const [announcements, setAnnouncements] = useState<ClientConfig['announcements']>([]);
  const timerRef = useRef<ReturnType<typeof setInterval>>(undefined);

  useEffect(() => {
    const poll = async () => {
      try {
        const config = await getClientConfig();
        if (config.force_logout) {
          onForceLogout();
          return;
        }
        setAnnouncements(config.announcements ?? []);
      } catch {
        // Silent fail — config polling is best-effort
      }
    };

    poll(); // Initial fetch
    timerRef.current = setInterval(poll, POLL_INTERVAL);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [onForceLogout]);

  return { announcements };
}
