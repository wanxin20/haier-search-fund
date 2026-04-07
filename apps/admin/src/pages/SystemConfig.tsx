import { useEffect, useState } from "react";
import { Table, Button, Modal, Input, Tag, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type { ConfigRecord, ApiErrorResponse } from "../types";
import { listConfig, updateConfig } from "../services/admin";

export default function SystemConfig() {
  const [data, setData] = useState<ConfigRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [editModal, setEditModal] = useState<{ open: boolean; record: ConfigRecord | null }>({ open: false, record: null });
  const [editValue, setEditValue] = useState("");
  const [saving, setSaving] = useState(false);

  const fetch = () => {
    setLoading(true);
    listConfig().then((res) => setData(res.data)).catch(() => message.error("加载系统配置失败")).finally(() => setLoading(false));
  };

  useEffect(() => { fetch(); }, []);

  const handleSave = async () => {
    if (!editModal.record) return;
    setSaving(true);
    try {
      const parsed = JSON.parse(editValue);
      await updateConfig(editModal.record.id, { value: parsed });
      message.success("已更新");
      setEditModal({ open: false, record: null });
      fetch();
    } catch (err) {
      if (err instanceof SyntaxError) {
        message.error("JSON 格式错误");
      } else {
        const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "更新失败";
        message.error(msg);
      }
    } finally {
      setSaving(false);
    }
  };

  const columns: ColumnsType<ConfigRecord> = [
    { title: "Key", dataIndex: "key", key: "key" },
    {
      title: "Value", dataIndex: "value", key: "value",
      render: (v: ConfigRecord["value"]) => <code style={{ fontSize: 12 }}>{JSON.stringify(v)}</code>,
      ellipsis: true,
    },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    {
      title: "分类", dataIndex: "category", key: "category",
      render: (c: string) => <Tag color={c === "client" ? "blue" : "default"}>{c}</Tag>,
    },
    {
      title: "操作", key: "actions",
      render: (_, record) => (
        <Button
          size="small"
          onClick={() => {
            setEditModal({ open: true, record });
            setEditValue(JSON.stringify(record.value, null, 2));
          }}
        >
          编辑
        </Button>
      ),
    },
  ];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>系统配置</h2>
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} pagination={false} />
      <Modal title={`编辑配置: ${editModal.record?.key}`} open={editModal.open} onCancel={() => setEditModal({ open: false, record: null })} onOk={handleSave} confirmLoading={saving} okText="确定" cancelText="取消">
        <Input.TextArea rows={8} value={editValue} onChange={(e) => setEditValue(e.target.value)} style={{ fontFamily: "monospace" }} />
      </Modal>
    </div>
  );
}
