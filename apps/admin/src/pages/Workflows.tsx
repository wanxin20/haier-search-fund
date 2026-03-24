import { Table, Button, Space, Tag } from "antd";
import type { ColumnsType } from "antd/es/table";

interface WorkflowRecord {
  id: string;
  name: string;
  description: string;
  nodeCount: number;
  runCount: number;
  status: "active" | "draft" | "disabled";
  updatedAt: string;
}

const columns: ColumnsType<WorkflowRecord> = [
  { title: "Name", dataIndex: "name", key: "name" },
  { title: "Description", dataIndex: "description", key: "description", ellipsis: true },
  { title: "Nodes", dataIndex: "nodeCount", key: "nodeCount" },
  { title: "Runs", dataIndex: "runCount", key: "runCount" },
  {
    title: "Status",
    dataIndex: "status",
    key: "status",
    render: (status: string) => {
      const colorMap: Record<string, string> = { active: "green", draft: "orange", disabled: "red" };
      return <Tag color={colorMap[status] ?? "default"}>{status}</Tag>;
    },
  },
  { title: "Updated", dataIndex: "updatedAt", key: "updatedAt" },
  {
    title: "Actions",
    key: "actions",
    render: () => (
      <Space>
        <Button size="small">Edit</Button>
        <Button size="small">Run</Button>
      </Space>
    ),
  },
];

export default function Workflows() {
  const data: WorkflowRecord[] = [];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Workflows</h2>
      <Table columns={columns} dataSource={data} rowKey="id" />
    </div>
  );
}
