import { useEffect, useState } from "react";
import { Table, Select, Space, Modal, Button } from "antd";
import type { ColumnsType } from "antd/es/table";
import api from "../services/api";

interface AuditRecord {
  id: string;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  detail: any;
  ip_address: string | null;
  created_at: string | null;
}

export default function AuditLogs() {
  const [data, setData] = useState<AuditRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [action, setAction] = useState<string | undefined>();
  const [resourceType, setResourceType] = useState<string | undefined>();
  const [detailModal, setDetailModal] = useState<{ open: boolean; data: any }>({ open: false, data: null });

  const fetch = (p = page) => {
    setLoading(true);
    api.get("/admin/audit-logs", { params: { offset: (p - 1) * 20, limit: 20, action, resource_type: resourceType } })
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetch(); }, [page, action, resourceType]);

  const columns: ColumnsType<AuditRecord> = [
    { title: "操作", dataIndex: "action", key: "action", width: 80 },
    { title: "资源类型", dataIndex: "resource_type", key: "resource_type", width: 100 },
    { title: "资源 ID", dataIndex: "resource_id", key: "resource_id", ellipsis: true },
    { title: "用户 ID", dataIndex: "user_id", key: "user_id", ellipsis: true },
    { title: "IP", dataIndex: "ip_address", key: "ip_address", width: 120 },
    {
      title: "时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
    {
      title: "详情", key: "detail",
      render: (_, record) => (
        <Button size="small" onClick={() => setDetailModal({ open: true, data: record.detail })}>
          查看
        </Button>
      ),
    },
  ];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>审计日志</h2>
      <Space style={{ marginBottom: 16 }}>
        <Select
          placeholder="操作类型" allowClear style={{ width: 120 }}
          options={["POST", "PUT", "PATCH", "DELETE"].map((v) => ({ value: v, label: v }))}
          onChange={setAction}
        />
        <Select
          placeholder="资源类型" allowClear style={{ width: 140 }}
          options={["auth", "users", "projects", "files", "skills", "memory", "workflows", "admin", "config"].map((v) => ({ value: v, label: v }))}
          onChange={setResourceType}
        />
      </Space>
      <Table
        columns={columns} dataSource={data} rowKey="id" loading={loading}
        pagination={{ current: page, total, pageSize: 20, onChange: setPage }}
      />
      <Modal title="详情" open={detailModal.open} onCancel={() => setDetailModal({ open: false, data: null })} footer={null}>
        <pre style={{ maxHeight: 400, overflow: "auto" }}>{JSON.stringify(detailModal.data, null, 2)}</pre>
      </Modal>
    </div>
  );
}
