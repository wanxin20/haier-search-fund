import { Navigate, Outlet } from "react-router-dom";
import { Spin, Result } from "antd";
import { useAuth } from "../contexts/AuthContext";

export default function AuthGuard() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", height: "100vh" }}>
        <Spin size="large" tip="验证登录状态..." />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.role !== "admin" && user.role !== "super_admin") {
    return (
      <Result
        status="403"
        title="无管理权限"
        subTitle="您的账号没有后台管理权限，请联系管理员。"
      />
    );
  }

  return <Outlet />;
}
