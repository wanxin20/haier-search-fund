import { useEffect, useState } from "react";
import { Table } from "antd";
import type { ColumnsType } from "antd/es/table";
import api from "../services/api";

interface WsRecord {
  id: string;
  name: string;
  description: string | null;
  owner_id: string;
  created_at: string | null;
}

export default function Workspaces() {
  const [data, setData] = useState<WsRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);

  useEffect(() => {
    setLoading(true);
    api.get("/workspaces", { params: { offset: (page - 1) * 20, limit: 20 } })
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .finally(() => setLoading(false));
  }, [page]);

  const columns: ColumnsType<WsRecord> = [
    { title: "名称", dataIndex: "name", key: "name" },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    { title: "所有者 ID", dataIndex: "owner_id", key: "owner_id", ellipsis: true },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
  ];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>工作空间</h2>
      <Table
        columns={columns} dataSource={data} rowKey="id" loading={loading}
        pagination={{ current: page, total, pageSize: 20, onChange: setPage }}
      />
    </div>
  );
}
