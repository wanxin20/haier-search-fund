import { Routes, Route, Navigate, Link, useLocation } from "react-router-dom";
import { ConfigProvider, Layout, Menu, theme, Button } from "antd";
import {
  DashboardOutlined,
  UserOutlined,
  ProjectOutlined,
  ThunderboltOutlined,
  AppstoreOutlined,
  BranchesOutlined,
  SettingOutlined,
  AuditOutlined,
  NotificationOutlined,
  LogoutOutlined,
} from "@ant-design/icons";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import AuthGuard from "./components/AuthGuard";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Users from "./pages/Users";
import Projects from "./pages/Projects";
import Skills from "./pages/Skills";
import Workspaces from "./pages/Workspaces";
import Workflows from "./pages/Workflows";
import Announcements from "./pages/Announcements";
import SystemConfig from "./pages/SystemConfig";
import AuditLogs from "./pages/AuditLogs";

const { Sider, Content, Header } = Layout;

const menuItems = [
  { key: "/", icon: <DashboardOutlined />, label: <Link to="/">仪表盘</Link> },
  { key: "/users", icon: <UserOutlined />, label: <Link to="/users">用户管理</Link> },
  { key: "/projects", icon: <ProjectOutlined />, label: <Link to="/projects">项目管理</Link> },
  { key: "/skills", icon: <ThunderboltOutlined />, label: <Link to="/skills">技能管理</Link> },
  { key: "/workspaces", icon: <AppstoreOutlined />, label: <Link to="/workspaces">工作空间</Link> },
  { key: "/workflows", icon: <BranchesOutlined />, label: <Link to="/workflows">工作流</Link> },
  { key: "/announcements", icon: <NotificationOutlined />, label: <Link to="/announcements">公告管理</Link> },
  { key: "/system-config", icon: <SettingOutlined />, label: <Link to="/system-config">系统配置</Link> },
  { key: "/audit-logs", icon: <AuditOutlined />, label: <Link to="/audit-logs">审计日志</Link> },
];

function AdminLayout() {
  const location = useLocation();
  const { user, logout } = useAuth();

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider width={220} theme="dark">
        <div style={{ padding: "16px 24px", color: "#fff", fontSize: 16, fontWeight: 600 }}>管理后台</div>
        <Menu theme="dark" mode="inline" selectedKeys={[location.pathname]} items={menuItems} />
      </Sider>
      <Layout>
        <Header
          style={{
            background: "#fff",
            padding: "0 24px",
            borderBottom: "1px solid #f0f0f0",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <span style={{ fontSize: 16, fontWeight: 500 }}>海尔搜索基金</span>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span>{user?.display_name || user?.username}</span>
            <Button type="text" icon={<LogoutOutlined />} onClick={logout}>
              退出
            </Button>
          </div>
        </Header>
        <Content style={{ margin: 24 }}>
          <Routes>
            <Route element={<AuthGuard />}>
              <Route path="" element={<Dashboard />} />
              <Route path="/users" element={<Users />} />
              <Route path="/projects" element={<Projects />} />
              <Route path="/skills" element={<Skills />} />
              <Route path="/workspaces" element={<Workspaces />} />
              <Route path="/workflows" element={<Workflows />} />
              <Route path="/announcements" element={<Announcements />} />
              <Route path="/system-config" element={<SystemConfig />} />
              <Route path="/audit-logs" element={<AuditLogs />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  );
}

export default function App() {
  return (
    <ConfigProvider
      theme={{
        algorithm: theme.defaultAlgorithm,
        token: { colorPrimary: "#2563eb" },
      }}
    >
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/*" element={<AdminLayout />} />
        </Routes>
      </AuthProvider>
    </ConfigProvider>
  );
}
