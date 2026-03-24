import { Routes, Route, Navigate, Link, useLocation } from "react-router-dom";
import { ConfigProvider, Layout, Menu, theme } from "antd";
import {
  DashboardOutlined,
  UserOutlined,
  ThunderboltOutlined,
  AppstoreOutlined,
  BranchesOutlined,
  SettingOutlined,
  AuditOutlined,
} from "@ant-design/icons";
import Dashboard from "./pages/Dashboard";
import Users from "./pages/Users";
import Skills from "./pages/Skills";
import Workspaces from "./pages/Workspaces";
import Workflows from "./pages/Workflows";
import SystemConfig from "./pages/SystemConfig";
import AuditLogs from "./pages/AuditLogs";

const { Sider, Content, Header } = Layout;

const menuItems = [
  { key: "/", icon: <DashboardOutlined />, label: <Link to="/">Dashboard</Link> },
  { key: "/users", icon: <UserOutlined />, label: <Link to="/users">Users</Link> },
  { key: "/skills", icon: <ThunderboltOutlined />, label: <Link to="/skills">Skills</Link> },
  { key: "/workspaces", icon: <AppstoreOutlined />, label: <Link to="/workspaces">Workspaces</Link> },
  { key: "/workflows", icon: <BranchesOutlined />, label: <Link to="/workflows">Workflows</Link> },
  { key: "/system-config", icon: <SettingOutlined />, label: <Link to="/system-config">System Config</Link> },
  { key: "/audit-logs", icon: <AuditOutlined />, label: <Link to="/audit-logs">Audit Logs</Link> },
];

export default function App() {
  const location = useLocation();

  return (
    <ConfigProvider
      theme={{
        algorithm: theme.defaultAlgorithm,
        token: {
          colorPrimary: "#2563eb",
        },
      }}
    >
      <Layout style={{ minHeight: "100vh" }}>
        <Sider width={220} theme="dark">
          <div style={{ padding: "16px 24px", color: "#fff", fontSize: 16, fontWeight: 600 }}>
            Admin Panel
          </div>
          <Menu
            theme="dark"
            mode="inline"
            selectedKeys={[location.pathname]}
            items={menuItems}
          />
        </Sider>
        <Layout>
          <Header style={{ background: "#fff", padding: "0 24px", borderBottom: "1px solid #f0f0f0" }}>
            <span style={{ fontSize: 16, fontWeight: 500 }}>Haier Search Fund Administration</span>
          </Header>
          <Content style={{ margin: 24 }}>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/users" element={<Users />} />
              <Route path="/skills" element={<Skills />} />
              <Route path="/workspaces" element={<Workspaces />} />
              <Route path="/workflows" element={<Workflows />} />
              <Route path="/system-config" element={<SystemConfig />} />
              <Route path="/audit-logs" element={<AuditLogs />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Content>
        </Layout>
      </Layout>
    </ConfigProvider>
  );
}
