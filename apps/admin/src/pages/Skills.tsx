import { useEffect, useState } from "react";
import { Table, Tag, Button, Space, Tabs, Modal, Input, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import api from "../services/api";

interface SkillRecord {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  version: string;
  author_id: string;
  status: string;
  downloads: number;
  created_at: string | null;
}

const STATUS_COLORS: Record<string, string> = {
  draft: "default", submitted: "orange", published: "green", archived: "red",
};
const STATUS_LABELS: Record<string, string> = {
  draft: "草稿", submitted: "待审核", published: "已发布", archived: "已下架",
};

export default function Skills() {
  const [data, setData] = useState<SkillRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<string | undefined>(undefined);
  const [reviewModal, setReviewModal] = useState<{ open: boolean; skillId: string }>({ open: false, skillId: "" });
  const [comment, setComment] = useState("");

  const fetchSkills = (status?: string) => {
    setLoading(true);
    api.get("/skills", { params: { status, limit: 100 } })
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchSkills(tab); }, [tab]);

  const handleReview = async (approved: boolean) => {
    try {
      await api.post(`/skills/${reviewModal.skillId}/review`, { approved, comment });
      message.success(approved ? "审核通过" : "已拒绝");
      setReviewModal({ open: false, skillId: "" });
      setComment("");
      fetchSkills(tab);
    } catch (err: any) {
      message.error(err.response?.data?.message || "操作失败");
    }
  };

  const handlePublish = async (id: string) => {
    await api.post(`/skills/${id}/publish`);
    message.success("已发布");
    fetchSkills(tab);
  };

  const handleArchive = async (id: string) => {
    await api.post(`/skills/${id}/archive`);
    message.success("已下架");
    fetchSkills(tab);
  };

  const columns: ColumnsType<SkillRecord> = [
    { title: "名称", dataIndex: "name", key: "name" },
    { title: "标识", dataIndex: "slug", key: "slug" },
    { title: "版本", dataIndex: "version", key: "version", width: 80 },
    {
      title: "状态", dataIndex: "status", key: "status",
      render: (s: string) => <Tag color={STATUS_COLORS[s]}>{STATUS_LABELS[s] || s}</Tag>,
    },
    { title: "下载量", dataIndex: "downloads", key: "downloads", width: 80 },
    {
      title: "操作", key: "actions",
      render: (_, record) => (
        <Space>
          {record.status === "submitted" && (
            <Button size="small" type="primary" onClick={() => setReviewModal({ open: true, skillId: record.id })}>
              审核
            </Button>
          )}
          {record.status === "archived" && (
            <Button size="small" onClick={() => handlePublish(record.id)}>重新上架</Button>
          )}
          {record.status === "published" && (
            <Button size="small" danger onClick={() => handleArchive(record.id)}>下架</Button>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>技能管理</h2>
      <Tabs
        activeKey={tab || "all"}
        onChange={(k) => setTab(k === "all" ? undefined : k)}
        items={[
          { key: "all", label: "全部" },
          { key: "submitted", label: "待审核" },
          { key: "published", label: "已发布" },
          { key: "draft", label: "草稿" },
          { key: "archived", label: "已下架" },
        ]}
      />
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} pagination={{ total, pageSize: 100 }} />
      <Modal
        title="技能审核" open={reviewModal.open}
        onCancel={() => { setReviewModal({ open: false, skillId: "" }); setComment(""); }}
        footer={[
          <Button key="reject" danger onClick={() => handleReview(false)}>拒绝</Button>,
          <Button key="approve" type="primary" onClick={() => handleReview(true)}>通过</Button>,
        ]}
      >
        <Input.TextArea rows={3} placeholder="审核意见（可选）" value={comment} onChange={(e) => setComment(e.target.value)} />
      </Modal>
    </div>
  );
}
