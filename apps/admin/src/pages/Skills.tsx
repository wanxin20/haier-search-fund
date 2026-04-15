import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Badge, Table, Tag, Button, Space, Tabs, Select, Popconfirm, Upload, Input, message } from "antd";
import { PlusOutlined, SettingOutlined, UploadOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type { SkillRecord, SkillCategoryItem, PendingVersionSkillRecord, ApiErrorResponse } from "../types";
import { useAuth } from "../contexts/AuthContext";
import {
  listSkills,
  getCategories,
  submitSkill,
  publishSkill,
  archiveSkill,
  deleteSkill,
  uploadSkillArchive,
  listPendingVersionSkills,
} from "../services/skills";

/** 状态颜色映射 */
const STATUS_COLORS: Record<string, string> = {
  draft: "default",
  submitted: "orange",
  published: "green",
  archived: "red",
};

/** 状态中文标签 */
const STATUS_LABELS: Record<string, string> = {
  draft: "草稿",
  submitted: "待审核",
  published: "已发布",
  archived: "已下架",
};

export default function Skills() {
  const navigate = useNavigate();
  const { hasPermission } = useAuth();
  const [data, setData] = useState<SkillRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [tab, setTab] = useState<string | undefined>(undefined);
  const [category, setCategory] = useState<string | undefined>(undefined);
  const [keyword, setKeyword] = useState<string>("");
  const [categories, setCategories] = useState<SkillCategoryItem[]>([]);
  const [pendingVersions, setPendingVersions] = useState<PendingVersionSkillRecord[]>([]);
  const [pendingLoading, setPendingLoading] = useState(false);
  const [pendingCount, setPendingCount] = useState(0);
  const [publishingId, setPublishingId] = useState<string | null>(null);
  const [archivingId, setArchivingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [submittingId, setSubmittingId] = useState<string | null>(null);

  /** 加载技能列表 */
  const fetchSkills = (status?: string, cat?: string, p = page, size = pageSize, kw = keyword) => {
    setLoading(true);
    listSkills({ status, category: cat, keyword: kw?.trim() || undefined, offset: (p - 1) * size, limit: size })
      .then((res) => {
        setData(res.data.items);
        setTotal(res.data.total);
      })
      .catch(() => message.error("加载技能列表失败"))
      .finally(() => setLoading(false));
  };

  /** 加载分类列表 */
  useEffect(() => {
    getCategories().then((res) => setCategories(res.data.categories)).catch(() => message.error("加载分类列表失败"));
  }, []);

  /** 加载待审核版本列表 */
  const fetchPendingVersions = () => {
    if (!hasPermission("skill:review")) return;
    setPendingLoading(true);
    listPendingVersionSkills()
      .then((res) => {
        setPendingVersions(res.data.items);
        setPendingCount(res.data.total);
      })
      .catch(() => { /* 非管理员可能 403，静默处理 */ })
      .finally(() => setPendingLoading(false));
  };

  /** 初始加载时获取待审核数量（用于角标） */
  useEffect(() => {
    fetchPendingVersions();
  }, []);

  useEffect(() => {
    if (tab !== "pending_versions") {
      fetchSkills(tab, category);
    }
  }, [tab, category, page, pageSize, keyword]);

  /** 提交审核 */
  const handleSubmit = async (id: string) => {
    setSubmittingId(id);
    try {
      await submitSkill(id);
      message.success("已提交审核");
      fetchSkills(tab, category);
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "提交失败",
      );
    } finally {
      setSubmittingId(null);
    }
  };

  /** 发布/重新上架 */
  const handlePublish = async (id: string) => {
    setPublishingId(id);
    try {
      await publishSkill(id);
      message.success("已发布");
      fetchSkills(tab, category);
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "发布失败",
      );
    } finally {
      setPublishingId(null);
    }
  };

  /** 下架 */
  const handleArchive = async (id: string) => {
    setArchivingId(id);
    try {
      await archiveSkill(id);
      message.success("已下架");
      fetchSkills(tab, category);
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "下架失败",
      );
    } finally {
      setArchivingId(null);
    }
  };

  /** 上传压缩包导入技能 */
  const handleUploadArchive = async (file: File) => {
    try {
      const res = await uploadSkillArchive(file);
      message.success(`技能 ${res.data.name} 导入成功（草稿状态）`);
      fetchSkills(tab, category);
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "导入失败",
      );
    }
  };

  /** 删除 */
  const handleDelete = async (id: string) => {
    setDeletingId(id);
    try {
      await deleteSkill(id);
      message.success("已删除");
      fetchSkills(tab, category);
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败",
      );
    } finally {
      setDeletingId(null);
    }
  };

  const columns: ColumnsType<SkillRecord> = [
    {
      title: "名称",
      dataIndex: "name",
      key: "name",
      render: (name: string, record) => (
        <a onClick={() => navigate(`/skills/${record.id}`)}>{name}</a>
      ),
    },
    { title: "标识", dataIndex: "slug", key: "slug", width: 150 },
    {
      title: "分类",
      dataIndex: "category",
      key: "category",
      width: 100,
      render: (c: string) => {
        const cat = categories.find((item) => item.code === c);
        return cat ? cat.label : c || "—";
      },
    },
    { title: "版本", dataIndex: "version", key: "version", width: 80 },
    {
      title: "状态",
      dataIndex: "status",
      key: "status",
      width: 100,
      render: (s: string) => (
        <Tag color={STATUS_COLORS[s]}>{STATUS_LABELS[s] || s}</Tag>
      ),
    },
    { title: "排序", dataIndex: "sort_order", key: "sort_order", width: 80 },
    { title: "下载量", dataIndex: "downloads", key: "downloads", width: 80 },
    {
      title: "操作",
      key: "actions",
      width: 240,
      render: (_, record) => (
        <Space>
          <Button
            size="small"
            onClick={() => navigate(`/skills/${record.id}`)}
          >
            详情
          </Button>
          {/* 草稿 → 提交审核（需要 skill:submit 权限） */}
          {record.status === "draft" && hasPermission("skill:submit") && (
            <Popconfirm title="确认提交审核？" okText="确认" cancelText="取消" onConfirm={() => handleSubmit(record.id)}>
              <Button size="small" type="primary" loading={submittingId === record.id}>
                提交审核
              </Button>
            </Popconfirm>
          )}
          {/* 待审核 → 跳转详情页审核 */}
          {record.status === "submitted" && hasPermission("skill:review") && (
            <Button
              size="small"
              type="primary"
              onClick={() => navigate(`/skills/${record.id}`)}
            >
              审核
            </Button>
          )}
          {/* 已下架 → 重新上架 */}
          {record.status === "archived" && hasPermission("skill:publish") && (
            <Button size="small" loading={publishingId === record.id} onClick={() => handlePublish(record.id)}>
              重新上架
            </Button>
          )}
          {/* 已发布 → 下架 */}
          {record.status === "published" && hasPermission("skill:archive") && (
            <Button size="small" danger loading={archivingId === record.id} onClick={() => handleArchive(record.id)}>
              下架
            </Button>
          )}
          {/* 草稿/已下架 → 删除 */}
          {(record.status === "draft" || record.status === "archived") &&
            hasPermission("skill:write") && (
              <Popconfirm title="确认删除？不可恢复" okText="确认" cancelText="取消" onConfirm={() => handleDelete(record.id)}>
                <Button size="small" danger loading={deletingId === record.id}>
                  删除
                </Button>
              </Popconfirm>
            )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>技能管理</h2>
        <Space>
          {hasPermission("skill:write") && (
            <Button
              icon={<SettingOutlined />}
              onClick={() => navigate("/skills/categories")}
            >
              分类管理
            </Button>
          )}
          {hasPermission("skill:write") && (
            <Upload
              accept=".zip,.rar"
              showUploadList={false}
              beforeUpload={(file) => {
                handleUploadArchive(file);
                return false;
              }}
            >
              <Button icon={<UploadOutlined />}>上传技能包</Button>
            </Upload>
          )}
          {hasPermission("skill:write") && (
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => navigate("/skills/create")}
            >
              创建技能
            </Button>
          )}
        </Space>
      </div>

      <div style={{ display: "flex", gap: 16, marginBottom: 16 }}>
        <Tabs
          activeKey={tab || "all"}
          onChange={(k) => {
            setTab(k === "all" ? undefined : k);
            setPage(1);
            if (k === "pending_versions") fetchPendingVersions();
          }}
          items={[
            { key: "all", label: "全部" },
            { key: "submitted", label: "待审核" },
            ...(hasPermission("skill:review")
              ? [{
                  key: "pending_versions",
                  label: <Badge count={pendingCount} size="small" offset={[6, -2]}>版本待审核</Badge>,
                }]
              : []),
            { key: "published", label: "已发布" },
            { key: "draft", label: "草稿" },
            { key: "archived", label: "已下架" },
          ]}
          style={{ flex: 1 }}
        />
        <Input.Search
          placeholder="搜索名称或标识"
          allowClear
          style={{ width: 220 }}
          onSearch={(v) => { setKeyword(v); setPage(1); }}
          onChange={(e) => { if (!e.target.value) { setKeyword(""); setPage(1); } }}
        />
        <Select
          placeholder="分类筛选"
          allowClear
          style={{ width: 150 }}
          value={category}
          onChange={(v) => { setCategory(v); setPage(1); }}
          options={categories.map((c) => ({ label: c.label, value: c.code }))}
        />
      </div>

      {tab === "pending_versions" ? (
        <Table<PendingVersionSkillRecord>
          dataSource={pendingVersions}
          rowKey="pending_version_id"
          loading={pendingLoading}
          pagination={false}
          locale={{ emptyText: "暂无待审核的版本更新" }}
          columns={[
            {
              title: "技能名称",
              dataIndex: "name",
              render: (name: string, r) => (
                <a onClick={() => navigate(`/skills/${r.id}`)}>{name}</a>
              ),
            },
            { title: "标识", dataIndex: "slug", width: 150 },
            {
              title: "分类",
              dataIndex: "category",
              width: 100,
              render: (c: string) => {
                const cat = categories.find((item) => item.code === c);
                return cat ? cat.label : c || "—";
              },
            },
            {
              title: "版本变更",
              width: 160,
              render: (_: unknown, r: PendingVersionSkillRecord) => (
                <span>
                  v{r.version} → <Tag color="orange">v{r.pending_version}</Tag>
                </span>
              ),
            },
            {
              title: "提交时间",
              dataIndex: "pending_created_at",
              width: 200,
              render: (t: string) => t || "—",
            },
            {
              title: "操作",
              width: 120,
              render: (_: unknown, r: PendingVersionSkillRecord) => (
                <Button
                  size="small"
                  type="primary"
                  onClick={() => navigate(`/skills/${r.id}?tab=versions&versionId=${r.pending_version_id}`)}
                >
                  审核版本
                </Button>
              ),
            },
          ]}
        />
      ) : (
        <Table
          columns={columns}
          dataSource={data}
          rowKey="id"
          loading={loading}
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
      )}
    </div>
  );
}
