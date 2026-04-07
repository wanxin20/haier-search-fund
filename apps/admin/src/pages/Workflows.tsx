import { useEffect, useState } from "react";
import { Table, Tag, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { WfRecord } from "../types";
import { listWorkflows } from "../services/workflows";

const STATUS_COLORS: Record<string, string> = { draft: "default", active: "green", paused: "orange", archived: "red" };

export default function Workflows() {
  const [data, setData] = useState<WfRecord[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    // admin 不传 project_id 时后端返回全部工作流
    listWorkflows({ limit: 100 })
      .then((res) => setData(res.data.items || []))
      .catch(() => { message.error("加载工作流列表失败"); setData([]); })
      .finally(() => setLoading(false));
  }, []);

  const columns: ColumnsType<WfRecord> = [
    { title: "名称", dataIndex: "name", key: "name" },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    { title: "触发类型", dataIndex: "trigger_type", key: "trigger_type" },
    {
      title: "状态", dataIndex: "status", key: "status",
      render: (s: string) => <Tag color={STATUS_COLORS[s]}>{s}</Tag>,
    },
    { title: "执行次数", dataIndex: "run_count", key: "run_count", width: 90 },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
  ];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>工作流</h2>
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} />
    </div>
  );
}
