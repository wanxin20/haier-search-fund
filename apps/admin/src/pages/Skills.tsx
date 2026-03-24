import { Table, Button, Space, Tag, Switch } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";

interface SkillRecord {
  id: string;
  name: string;
  description: string;
  category: string;
  enabled: boolean;
  usageCount: number;
}

const columns: ColumnsType<SkillRecord> = [
  { title: "Name", dataIndex: "name", key: "name" },
  { title: "Description", dataIndex: "description", key: "description", ellipsis: true },
  {
    title: "Category",
    dataIndex: "category",
    key: "category",
    render: (cat: string) => <Tag>{cat}</Tag>,
  },
  {
    title: "Enabled",
    dataIndex: "enabled",
    key: "enabled",
    render: (enabled: boolean) => <Switch checked={enabled} size="small" />,
  },
  { title: "Usage", dataIndex: "usageCount", key: "usageCount" },
  {
    title: "Actions",
    key: "actions",
    render: () => (
      <Space>
        <Button size="small">Edit</Button>
        <Button size="small" danger>
          Delete
        </Button>
      </Space>
    ),
  },
];

export default function Skills() {
  const data: SkillRecord[] = [];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2>Skills Management</h2>
        <Button type="primary" icon={<PlusOutlined />}>
          Add Skill
        </Button>
      </div>
      <Table columns={columns} dataSource={data} rowKey="id" />
    </div>
  );
}
