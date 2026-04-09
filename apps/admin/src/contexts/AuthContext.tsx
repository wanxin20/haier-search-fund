import { createContext, useContext, useState, useEffect, useCallback, type ReactNode } from "react";
import type { UserInfo } from "../types";
import { getMe, login as loginApi, logout as logoutApi, getMyPermissions } from "../services/auth";

interface AuthState {
  user: UserInfo | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  loginWithToken: (accessToken: string, refreshToken: string, userInfo: UserInfo) => Promise<void>;
  logout: () => Promise<void>;
  hasPermission: (perm: string) => boolean;
}

const AuthContext = createContext<AuthState>({
  user: null,
  loading: true,
  login: async () => {},
  loginWithToken: async () => {},
  logout: async () => {},
  hasPermission: () => false,
});

async function fetchPermissions(): Promise<string[]> {
  try {
    const res = await getMyPermissions();
    return res.data.permissions;
  } catch {
    return [];
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loading, setLoading] = useState(true);

  // 启动时验证已有 token
  useEffect(() => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      setLoading(false);
      return;
    }
    (async () => {
      try {
        const [meRes, perms] = await Promise.all([getMe(), fetchPermissions()]);
        setUser({ ...meRes.data, permissions: perms });
      } catch {
        localStorage.removeItem("access_token");
        localStorage.removeItem("refresh_token");
        localStorage.removeItem("user");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const res = await loginApi({ username, password });
    localStorage.setItem("access_token", res.data.access_token);
    localStorage.setItem("refresh_token", res.data.refresh_token);
    const perms = await fetchPermissions();
    const loginUser = res.data.user;
    if (loginUser) {
      setUser({ ...loginUser, permissions: perms });
    }
  }, []);

  const loginWithToken = useCallback(async (accessToken: string, refreshToken: string, userInfo: UserInfo) => {
    localStorage.setItem("access_token", accessToken);
    localStorage.setItem("refresh_token", refreshToken);
    const perms = await fetchPermissions();
    setUser({ ...userInfo, permissions: perms });
  }, []);

  const logout = useCallback(async () => {
    const accessToken = localStorage.getItem("access_token");
    const refreshToken = localStorage.getItem("refresh_token");
    // 服务端撤销 Token（best-effort，即使失败也继续清理本地状态）
    if (accessToken) {
      try {
        await logoutApi({
          access_token: accessToken,
          refresh_token: refreshToken || undefined,
        });
      } catch {
        // 服务端登出失败不阻塞本地清理
      }
    }
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    localStorage.removeItem("user");
    setUser(null);
  }, []);

  const hasPermission = useCallback(
    (perm: string): boolean => {
      if (!user) return false;
      return user.permissions.includes("*") || user.permissions.includes(perm);
    },
    [user],
  );

  return (
    <AuthContext.Provider value={{ user, loading, login, loginWithToken, logout, hasPermission }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
