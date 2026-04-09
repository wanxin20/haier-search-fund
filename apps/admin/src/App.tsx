import { useMemo } from "react";
import { Routes, Route, Navigate, Link, useLocation } from "react-router-dom";
import { ConfigProvider, Layout, Menu, theme, Button } from "antd";
import zhCN from "antd/locale/zh_CN";
import type { ItemType } from "antd/es/menu/interface";
import {
  DashboardOutlined,
  UserOutlined,
  ProjectOutlined,
  ThunderboltOutlined,
  BranchesOutlined,
  SettingOutlined,
  AuditOutlined,
  NotificationOutlined,
  LogoutOutlined,
  ScheduleOutlined,
  ApiOutlined,
} from "@ant-design/icons";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import AuthGuard from "./components/AuthGuard";
import Login from "./pages/Login";
import SSOCallback from "./pages/SSOCallback";
import Dashboard from "./pages/Dashboard";
import Users from "./pages/Users";
import Projects from "./pages/Projects";
import ProjectDetail from "./pages/ProjectDetail";
import Skills from "./pages/Skills";
import SkillCreate from "./pages/SkillCreate";
import SkillDetail from "./pages/SkillDetail";
import SkillCategories from "./pages/SkillCategories";
import Workflows from "./pages/Workflows";
import Announcements from "./pages/Announcements";
import AsyncTasks from "./pages/AsyncTasks";
import SystemConfig from "./pages/SystemConfig";
import AuditLogs from "./pages/AuditLogs";
import McpServices from "./pages/McpServices";

const { Sider, Content, Header } = Layout;

interface MenuItem {
  key: string;
  icon: React.ReactNode;
  label: string;
  permission: string;
}

const allMenuItems: MenuItem[] = [
  { key: "/", icon: <DashboardOutlined />, label: "仪表盘", permission: "admin:dashboard" },
  { key: "/users", icon: <UserOutlined />, label: "用户管理", permission: "user:manage" },
  { key: "/projects", icon: <ProjectOutlined />, label: "项目管理", permission: "project:read" },
  { key: "/skills", icon: <ThunderboltOutlined />, label: "技能管理", permission: "skill:read" },
  { key: "/mcp-services", icon: <ApiOutlined />, label: "MCP 服务管理", permission: "admin:config" },
  { key: "/workflows", icon: <BranchesOutlined />, label: "工作流", permission: "workflow:read" },
  { key: "/announcements", icon: <NotificationOutlined />, label: "公告管理", permission: "admin:dashboard" },
  { key: "/async-tasks", icon: <ScheduleOutlined />, label: "异步任务", permission: "admin:dashboard" },
  { key: "/system-config", icon: <SettingOutlined />, label: "系统配置", permission: "admin:config" },
  { key: "/audit-logs", icon: <AuditOutlined />, label: "审计日志", permission: "admin:audit" },
];

function AdminLayout() {
  const location = useLocation();
  const { user, logout, hasPermission } = useAuth();

  const visibleMenuItems: ItemType[] = useMemo(
    () =>
      allMenuItems
        .filter((item) => hasPermission(item.permission))
        .map((item) => ({
          key: item.key,
          icon: item.icon,
          label: <Link to={item.key}>{item.label}</Link>,
        })),
    [hasPermission],
  );

  // 默认首页：用户有权限的第一个菜单
  const defaultPath = useMemo(() => {
    const first = allMenuItems.find((item) => hasPermission(item.permission));
    return first?.key ?? "/";
  }, [hasPermission]);

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider width={220} theme="dark">
        <div style={{ padding: "16px 24px", color: "#fff", fontSize: 16, fontWeight: 600 }}>管理后台</div>
        <Menu theme="dark" mode="inline" selectedKeys={[location.pathname]} items={visibleMenuItems} />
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
              <Route
                path=""
                element={hasPermission("admin:dashboard") ? <Dashboard /> : <Navigate to={defaultPath} replace />}
              />
              <Route path="/users" element={<Users />} />
              <Route path="/projects" element={<Projects />} />
              <Route path="/projects/:id" element={<ProjectDetail />} />
              <Route path="/skills" element={<Skills />} />
              <Route path="/skills/create" element={<SkillCreate />} />
              <Route path="/skills/:id" element={<SkillDetail />} />
              <Route path="/skills/categories" element={<SkillCategories />} />
              <Route path="/skills/:id/edit" element={<SkillCreate />} />
              <Route path="/workflows" element={<Workflows />} />
              <Route path="/async-tasks" element={<AsyncTasks />} />
              <Route path="/mcp-services" element={<McpServices />} />
              <Route path="/announcements" element={<Announcements />} />
              <Route path="/system-config" element={<SystemConfig />} />
              <Route path="/audit-logs" element={<AuditLogs />} />
            </Route>
            <Route path="*" element={<Navigate to={defaultPath} replace />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  );
}

export default function App() {
  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        algorithm: theme.defaultAlgorithm,
        token: { colorPrimary: "#4569D4" },
        components: {
          Menu: {
            darkItemSelectedBg: "rgba(69,105,212,0.4)",
            darkItemSelectedColor: "#fff",
          },
        },
      }}
    >
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/sso/callback" element={<SSOCallback />} />
          <Route path="/*" element={<AdminLayout />} />
        </Routes>
      </AuthProvider>
    </ConfigProvider>
  );
}
