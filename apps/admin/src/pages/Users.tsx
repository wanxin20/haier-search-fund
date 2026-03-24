import { Table, Button, Space, Tag } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";

interface UserRecord {
  id: string;
  username: string;
  email: string;
  role: string;
  status: "active" | "disabled";
  createdAt: string;
}

const columns: ColumnsType<UserRecord> = [
  { title: "Username", dataIndex: "username", key: "username" },
  { title: "Email", dataIndex: "email", key: "email" },
  {
    title: "Role",
    dataIndex: "role",
    key: "role",
    render: (role: string) => (
      <Tag color={role === "admin" ? "blue" : "default"}>{role}</Tag>
    ),
  },
  {
    title: "Status",
    dataIndex: "status",
    key: "status",
    render: (status: string) => (
      <Tag color={status === "active" ? "green" : "red"}>{status}</Tag>
    ),
  },
  { title: "Created", dataIndex: "createdAt", key: "createdAt" },
  {
    title: "Actions",
    key: "actions",
    render: () => (
      <Space>
        <Button size="small">Edit</Button>
        <Button size="small" danger>
          Disable
        </Button>
      </Space>
    ),
  },
];

export default function Users() {
  const data: UserRecord[] = [];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2>User Management</h2>
        <Button type="primary" icon={<PlusOutlined />}>
          Add User
        </Button>
      </div>
      <Table columns={columns} dataSource={data} rowKey="id" />
    </div>
  );
}
