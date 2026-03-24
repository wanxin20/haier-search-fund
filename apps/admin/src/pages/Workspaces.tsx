import { Table, Button, Space, Tag } from "antd";
import type { ColumnsType } from "antd/es/table";

interface WorkspaceRecord {
  id: string;
  name: string;
  owner: string;
  memberCount: number;
  conversationCount: number;
  status: "active" | "archived";
  createdAt: string;
}

const columns: ColumnsType<WorkspaceRecord> = [
  { title: "Name", dataIndex: "name", key: "name" },
  { title: "Owner", dataIndex: "owner", key: "owner" },
  { title: "Members", dataIndex: "memberCount", key: "memberCount" },
  { title: "Conversations", dataIndex: "conversationCount", key: "conversationCount" },
  {
    title: "Status",
    dataIndex: "status",
    key: "status",
    render: (status: string) => (
      <Tag color={status === "active" ? "green" : "default"}>{status}</Tag>
    ),
  },
  { title: "Created", dataIndex: "createdAt", key: "createdAt" },
  {
    title: "Actions",
    key: "actions",
    render: () => (
      <Space>
        <Button size="small">View</Button>
        <Button size="small" danger>
          Archive
        </Button>
      </Space>
    ),
  },
];

export default function Workspaces() {
  const data: WorkspaceRecord[] = [];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Workspaces</h2>
      <Table columns={columns} dataSource={data} rowKey="id" />
    </div>
  );
}
