import { useEffect, useState } from "react";
import { Table, Button, Space, Tag, Modal, Form, Input, Select, message, Popconfirm } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type { AnnRecord, AnnouncementRequest, ApiErrorResponse } from "../types";
import { listAnnouncements, createAnnouncement, updateAnnouncement, toggleAnnouncement, deleteAnnouncement } from "../services/announcements";

const CAT_COLORS: Record<string, string> = { info: "blue", warning: "orange", critical: "red" };

export default function Announcements() {
  const [data, setData] = useState<AnnRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [form] = Form.useForm();
  const [saving, setSaving] = useState(false);
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const fetch = () => {
    setLoading(true);
    listAnnouncements({ active_only: false })
      .then((res) => setData(res.data))
      .catch(() => message.error("加载公告列表失败"))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetch(); }, []);

  const handleSave = async (values: AnnouncementRequest) => {
    setSaving(true);
    try {
      if (editId) {
        await updateAnnouncement(editId, values);
      } else {
        await createAnnouncement(values);
      }
      message.success(editId ? "已更新" : "已创建");
      setModalOpen(false);
      setEditId(null);
      form.resetFields();
      fetch();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败");
    } finally {
      setSaving(false);
    }
  };

  const toggle = async (id: string) => {
    setTogglingId(id);
    try {
      await toggleAnnouncement(id);
      fetch();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败");
    } finally {
      setTogglingId(null);
    }
  };

  const remove = async (id: string) => {
    setDeletingId(id);
    try {
      await deleteAnnouncement(id);
      message.success("已删除");
      fetch();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败");
    } finally {
      setDeletingId(null);
    }
  };

  const openEdit = (record: AnnRecord) => {
    setEditId(record.id);
    form.setFieldsValue({ title: record.title, content: record.content, category: record.category });
    setModalOpen(true);
  };

  const columns: ColumnsType<AnnRecord> = [
    { title: "标题", dataIndex: "title", key: "title" },
    {
      title: "类别", dataIndex: "category", key: "category",
      render: (c: string) => <Tag color={CAT_COLORS[c]}>{c}</Tag>,
    },
    {
      title: "状态", dataIndex: "is_active", key: "is_active",
      render: (v: boolean) => <Tag color={v ? "green" : "default"}>{v ? "激活" : "关闭"}</Tag>,
    },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
    {
      title: "操作", key: "actions",
      render: (_, record) => (
        <Space>
          <Button size="small" onClick={() => openEdit(record)}>编辑</Button>
          <Button size="small" loading={togglingId === record.id} onClick={() => toggle(record.id)}>{record.is_active ? "关闭" : "激活"}</Button>
          <Popconfirm title="确认删除？" okText="确认" cancelText="取消" onConfirm={() => remove(record.id)}>
            <Button size="small" danger loading={deletingId === record.id}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2>公告管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditId(null); form.resetFields(); setModalOpen(true); }}>
          发布公告
        </Button>
      </div>
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} />
      <Modal title={editId ? "编辑公告" : "发布公告"} open={modalOpen} onCancel={() => setModalOpen(false)} onOk={() => form.submit()} confirmLoading={saving} okText="保存" cancelText="取消" destroyOnClose>
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="title" label="标题" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="content" label="内容" rules={[{ required: true }]}><Input.TextArea rows={4} /></Form.Item>
          <Form.Item name="category" label="类别" initialValue="info">
            <Select options={[{ value: "info", label: "信息" }, { value: "warning", label: "警告" }, { value: "critical", label: "紧急" }]} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
