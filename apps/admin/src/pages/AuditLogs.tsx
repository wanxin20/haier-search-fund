import { useEffect, useState } from "react";
import { Table, Select, Space, Modal, Button, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { AuditRecord } from "../types";
import { listAuditLogs } from "../services/admin";

export default function AuditLogs() {
  const [data, setData] = useState<AuditRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [action, setAction] = useState<string | undefined>();
  const [resourceType, setResourceType] = useState<string | undefined>();
  const [detailModal, setDetailModal] = useState<{ open: boolean; data: Record<string, unknown> | null }>({ open: false, data: null });

  const fetch = (p = page, size = pageSize) => {
    setLoading(true);
    listAuditLogs({ offset: (p - 1) * size, limit: size, action, resource_type: resourceType })
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .catch(() => message.error("加载审计日志失败"))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetch(); }, [page, pageSize, action, resourceType]);

  const columns: ColumnsType<AuditRecord> = [
    { title: "操作", dataIndex: "action", key: "action", width: 80 },
    { title: "资源类型", dataIndex: "resource_type", key: "resource_type", width: 100 },
    { title: "资源 ID", dataIndex: "resource_id", key: "resource_id", ellipsis: true },
    { title: "用户账号", dataIndex: "username", key: "username", ellipsis: true },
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
        pagination={{
          current: page,
          total,
          pageSize,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50, 100],
          onChange: (p, size) => {
            if (size !== pageSize) { setPageSize(size); setPage(1); }
            else { setPage(p); }
          },
        }}
      />
      <Modal title="详情" open={detailModal.open} onCancel={() => setDetailModal({ open: false, data: null })} footer={null}>
        <pre style={{ maxHeight: 400, overflow: "auto" }}>{JSON.stringify(detailModal.data, null, 2)}</pre>
      </Modal>
    </div>
  );
}
