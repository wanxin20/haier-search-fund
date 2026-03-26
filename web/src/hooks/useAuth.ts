import { useState, useEffect, useCallback } from 'react';
import { cloudLogin, cloudLogout, cloudMe, cloudAuthStatus, type CloudUser } from '../lib/cloud-api';

interface AuthState {
  loading: boolean;
  authenticated: boolean;
  user: CloudUser | null;
  error: string | null;
}

export function useAuth() {
  const [state, setState] = useState<AuthState>({
    loading: true,
    authenticated: false,
    user: null,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { authenticated } = await cloudAuthStatus();
        if (!authenticated || cancelled) {
          setState({ loading: false, authenticated: false, user: null, error: null });
          return;
        }
        const { user } = await cloudMe();
        if (!cancelled) {
          setState({ loading: false, authenticated: true, user, error: null });
        }
      } catch {
        if (!cancelled) {
          setState({ loading: false, authenticated: false, user: null, error: null });
        }
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    setState(s => ({ ...s, loading: true, error: null }));
    try {
      const result = await cloudLogin(username, password);
      if (result.ok && result.user) {
        setState({ loading: false, authenticated: true, user: result.user, error: null });
        return true;
      }
      setState(s => ({ ...s, loading: false, error: result.error ?? 'Login failed' }));
      return false;
    } catch (e) {
      setState(s => ({ ...s, loading: false, error: String(e) }));
      return false;
    }
  }, []);

  const logout = useCallback(async () => {
    await cloudLogout();
    setState({ loading: false, authenticated: false, user: null, error: null });
  }, []);

  return { ...state, login, logout };
}
