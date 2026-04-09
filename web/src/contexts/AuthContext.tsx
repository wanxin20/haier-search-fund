import { createContext, useContext, useEffect, useRef, type ReactNode } from 'react';
import { useAuth } from '../hooks/useAuth';
import type { CloudUser } from '../lib/cloud-api';

interface AuthContextValue {
  loading: boolean;
  authenticated: boolean;
  user: CloudUser | null;
  error: string | null;
  ssoLogin: (username: string, password: string) => Promise<boolean>;
  startSSORedirect: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const logoutRef = useRef(auth.logout);
  logoutRef.current = auth.logout;

  useEffect(() => {
    const handler = () => { logoutRef.current(); };
    window.addEventListener('auth:expired', handler);
    return () => window.removeEventListener('auth:expired', handler);
  }, []);

  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
}

export function useAuthContext(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuthContext must be inside AuthProvider');
  return ctx;
}
