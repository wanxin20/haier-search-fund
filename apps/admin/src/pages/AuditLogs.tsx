import { Table, Tag, DatePicker, Select, Space } from "antd";
import type { ColumnsType } from "antd/es/table";

const { RangePicker } = DatePicker;

interface AuditLogRecord {
  id: string;
  timestamp: string;
  user: string;
  action: string;
  resource: string;
  details: string;
  level: "info" | "warning" | "error";
}

const columns: ColumnsType<AuditLogRecord> = [
  { title: "Timestamp", dataIndex: "timestamp", key: "timestamp", width: 180 },
  { title: "User", dataIndex: "user", key: "user", width: 120 },
  {
    title: "Action",
    dataIndex: "action",
    key: "action",
    width: 150,
    render: (action: string) => <Tag>{action}</Tag>,
  },
  { title: "Resource", dataIndex: "resource", key: "resource", width: 150 },
  { title: "Details", dataIndex: "details", key: "details", ellipsis: true },
  {
    title: "Level",
    dataIndex: "level",
    key: "level",
    width: 100,
    render: (level: string) => {
      const colorMap: Record<string, string> = { info: "blue", warning: "orange", error: "red" };
      return <Tag color={colorMap[level] ?? "default"}>{level}</Tag>;
    },
  },
];

export default function AuditLogs() {
  const data: AuditLogRecord[] = [];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Audit Logs</h2>

      <Space style={{ marginBottom: 16 }}>
        <RangePicker />
        <Select
          placeholder="Filter by level"
          allowClear
          style={{ width: 150 }}
          options={[
            { value: "info", label: "Info" },
            { value: "warning", label: "Warning" },
            { value: "error", label: "Error" },
          ]}
        />
        <Select
          placeholder="Filter by action"
          allowClear
          style={{ width: 200 }}
          options={[
            { value: "login", label: "Login" },
            { value: "create", label: "Create" },
            { value: "update", label: "Update" },
            { value: "delete", label: "Delete" },
          ]}
        />
      </Space>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        pagination={{ pageSize: 20 }}
      />
    </div>
  );
}
