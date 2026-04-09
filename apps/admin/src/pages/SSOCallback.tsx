import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Spin, Result, Button } from "antd";
import { useAuth } from "../contexts/AuthContext";
import { ssoCallback } from "../services/sso";
import type { AxiosResponse } from "axios";

// 模块级 promise 去重：StrictMode 双重 mount 共享同一个请求，避免授权码被重复消费
let _callbackInflight: Promise<AxiosResponse> | null = null;

export default function SSOCallback() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { loginWithToken } = useAuth();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const code = searchParams.get("code");
    const state = searchParams.get("state");
    const savedState = sessionStorage.getItem("sso_state");

    if (!code) {
      setError("未获取到授权码，请重新登录");
      return;
    }

    if (savedState && state !== savedState) {
      setError("安全校验失败（state 不匹配），请重新登录");
      return;
    }

    if (!_callbackInflight) {
      _callbackInflight = ssoCallback(code, state || "");
    }
    _callbackInflight
      .then(async ({ data }) => {
        _callbackInflight = null;
        if (cancelled) return;
        await loginWithToken(data.access_token, data.refresh_token, data.user!);
        sessionStorage.removeItem("sso_state");
        navigate("/", { replace: true });
      })
      .catch((err) => {
        _callbackInflight = null;
        if (cancelled) return;
        const msg =
          err?.response?.data?.message || "SSO 登录失败，请重试";
        setError(msg);
      });

    return () => { cancelled = true; };
  }, []);

  if (error) {
    return (
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", minHeight: "100vh" }}>
        <Result
          status="error"
          title="登录失败"
          subTitle={error}
          extra={
            <Button type="primary" onClick={() => navigate("/login", { replace: true })}>
              返回登录页
            </Button>
          }
        />
      </div>
    );
  }

  return (
    <div style={{ display: "flex", justifyContent: "center", alignItems: "center", minHeight: "100vh" }}>
      <Spin size="large" tip="正在通过海尔统一身份认证登录..." />
    </div>
  );
}
