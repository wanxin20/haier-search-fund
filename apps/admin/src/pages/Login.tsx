import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Card, Form, Input, Button, Typography, Divider, message } from "antd";
import { UserOutlined, LockOutlined, SafetyCertificateOutlined } from "@ant-design/icons";
import type { AxiosError } from "axios";
import type { ApiErrorResponse } from "../types";
import { useAuth } from "../contexts/AuthContext";
import { getSSOAuthorizeUrl } from "../services/sso";

const { Title } = Typography;

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [ssoLoading, setSsoLoading] = useState(false);

  const onFinish = async (values: { username: string; password: string }) => {
    setLoading(true);
    try {
      await login(values.username, values.password);
      message.success("登录成功");
      navigate("/", { replace: true });
    } catch (err) {
      const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "登录失败";
      message.error(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleSSOLogin = async () => {
    setSsoLoading(true);
    try {
      const callbackUrl = window.location.origin + "/admin/sso/callback";
      const { data } = await getSSOAuthorizeUrl(callbackUrl);
      sessionStorage.setItem("sso_state", data.state);
      window.location.href = data.authorize_url;
    } catch {
      message.error("获取 SSO 登录地址失败，请重试");
      setSsoLoading(false);
    }
  };

  return (
    <div style={{
      display: "flex",
      justifyContent: "center",
      alignItems: "center",
      minHeight: "100vh",
      background: "linear-gradient(135deg, #005AAA 0%, #004088 100%)",
    }}>
      <Card
        style={{
          width: 400,
          borderRadius: 16,
          border: "1px solid rgba(0, 90, 170, 0.08)",
          boxShadow: "0 4px 16px rgba(0, 40, 90, 0.12)",
        }}
        styles={{ body: { padding: 32 } }}
      >
        <div style={{ textAlign: "center", marginBottom: 28 }}>
          <Title level={3} style={{ margin: 0, color: "#1e2d6b" }}>
            海尔·搜索基金
          </Title>
          <div style={{ marginTop: 8, fontSize: 13, color: "#6b7897" }}>管理后台登录</div>
        </div>
        <Form onFinish={onFinish} size="large">
          <Form.Item name="username" rules={[{ required: true, message: "请输入用户名" }]}>
            <Input prefix={<UserOutlined />} placeholder="用户名" />
          </Form.Item>
          <Form.Item name="password" rules={[{ required: true, message: "请输入密码" }]}>
            <Input.Password prefix={<LockOutlined />} placeholder="密码" />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit" loading={loading} block>
              登录
            </Button>
          </Form.Item>
        </Form>
        <Divider plain>或</Divider>
        <Button
          block
          size="large"
          icon={<SafetyCertificateOutlined />}
          loading={ssoLoading}
          onClick={handleSSOLogin}
        >
          海尔统一身份认证登录
        </Button>
      </Card>
    </div>
  );
}
