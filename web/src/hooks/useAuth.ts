import { useState, useEffect, useCallback } from 'react';
import {
  cloudSSOLogin, cloudSSOCallbackLogin,
  cloudLogout, cloudAuthStatus, getSSOAuthorizeUrl,
  type CloudUser,
} from '../lib/cloud-api';

interface AuthState {
  loading: boolean;
  authenticated: boolean;
  user: CloudUser | null;
  error: string | null;
}

// 模块级 promise 去重：StrictMode 双重 mount 时两个 useEffect 共享同一个请求
type LoginResult = { ok: boolean; user?: CloudUser; error?: string };
let _ssoCallbackInflight: Promise<LoginResult> | null = null;

export function useAuth() {
  // [云端已禁用] 初始态直接为"已就绪、未登录"，不再触发任何云端认证请求
  const [state, setState] = useState<AuthState>({
    loading: false,
    authenticated: false,
    user: null,
    error: null,
  });

  // [云端已禁用] 原启动时的 SSO 回调检查 + cloudAuthStatus() 探活整段注释
  // useEffect(() => {
  //   let cancelled = false;
  //   (async () => {
  //     const params = new URLSearchParams(window.location.search);
  //     const ssoCode = params.get('code');
  //     const ssoState = params.get('state');
  //     const savedState = sessionStorage.getItem('sso_state');
  //
  //     if (ssoCode && savedState && ssoState === savedState) {
  //       try {
  //         // 复用同一个 promise 避免授权码被重复消费
  //         if (!_ssoCallbackInflight) {
  //           _ssoCallbackInflight = cloudSSOCallbackLogin(ssoCode, ssoState);
  //         }
  //         const result = await _ssoCallbackInflight;
  //         _ssoCallbackInflight = null;
  //         // 回调成功后再清除，确保 StrictMode 第二次 mount 仍能检测到参数
  //         sessionStorage.removeItem('sso_state');
  //         window.history.replaceState({}, '', window.location.pathname);
  //         if (cancelled) return;
  //         if (result.ok && result.user) {
  //           setState({ loading: false, authenticated: true, user: result.user, error: null });
  //         } else {
  //           setState({ loading: false, authenticated: false, user: null, error: result.error ?? 'SSO 登录失败' });
  //         }
  //       } catch {
  //         _ssoCallbackInflight = null;
  //         sessionStorage.removeItem('sso_state');
  //         window.history.replaceState({}, '', window.location.pathname);
  //         if (!cancelled) setState({ loading: false, authenticated: false, user: null, error: 'SSO 登录失败' });
  //       }
  //       return;
  //     }
  //
  //     try {
  //       const result = await cloudAuthStatus();
  //       if (cancelled) return;
  //       if (result.authenticated && result.user) {
  //         setState({ loading: false, authenticated: true, user: result.user, error: null });
  //       } else {
  //         setState({ loading: false, authenticated: false, user: null, error: null });
  //       }
  //     } catch {
  //       if (!cancelled) {
  //         setState({ loading: false, authenticated: false, user: null, error: null });
  //       }
  //     }
  //   })();
  //   return () => { cancelled = true; };
  // }, []);

  const ssoLogin = useCallback(async (username: string, password: string) => {
    setState(s => ({ ...s, loading: true, error: null }));
    try {
      const result = await cloudSSOLogin(username, password);
      if (result.ok && result.user) {
        setState({ loading: false, authenticated: true, user: result.user, error: null });
        return true;
      }
      setState(s => ({ ...s, loading: false, error: result.error ?? '登录失败' }));
      return false;
    } catch (e) {
      setState(s => ({ ...s, loading: false, error: String(e) }));
      return false;
    }
  }, []);

  const startSSORedirect = useCallback(async () => {
    setState(s => ({ ...s, loading: true, error: null }));
    try {
      const callbackUrl = window.location.origin + window.location.pathname;
      const data = await getSSOAuthorizeUrl(callbackUrl);
      sessionStorage.setItem('sso_state', data.state);
      window.location.href = data.authorize_url;
    } catch {
      setState(s => ({ ...s, loading: false, error: '获取 SSO 登录地址失败，请重试' }));
    }
  }, []);

  const logout = useCallback(async () => {
    await cloudLogout();
    setState({ loading: false, authenticated: false, user: null, error: null });
  }, []);

  return { ...state, ssoLogin, startSSORedirect, logout };
}
