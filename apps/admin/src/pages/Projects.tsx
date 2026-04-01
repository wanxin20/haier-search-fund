import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Table, Tag, Select, Button, Space, Modal, Form, Input, Popconfirm, message,
} from "antd";
import { PlusOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type {
  ProjectRecord, ApiErrorResponse, WsRecord,
  CreateProjectRequest, UpdateProjectRequest,
} from "../types";
import {
  listProjects, createProject, updateProject, deleteProject, updateProjectStage,
} from "../services/projects";
import { listWorkspaces } from "../services/workspaces";
import { useAuth } from "../contexts/AuthContext";

const STAGE_LABELS: Record<string, string> = {
  research: "立项调研", screening: "初筛通过", due_diligence: "深度尽调",
  investment_review: "投决会审", signing: "签约交割", post_investment: "投后管理",
};

const STAGE_COLORS: Record<string, string> = {
  research: "blue", screening: "green", due_diligence: "orange",
  investment_review: "purple", signing: "magenta", post_investment: "cyan",
};

const STAGE_OPTIONS = Object.entries(STAGE_LABELS).map(([value, label]) => ({ value, label }));

const PRIORITY_LABELS: Record<string, string> = { low: "低", medium: "中", high: "高", urgent: "紧急" };
const PRIORITY_COLORS: Record<string, string> = { low: "default", medium: "blue", high: "orange", urgent: "red" };
const PRIORITY_OPTIONS = Object.entries(PRIORITY_LABELS).map(([value, label]) => ({ value, label }));

export default function Projects() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("project:write");

  const [data, setData] = useState<ProjectRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  // 工作空间筛选
  const [workspaces, setWorkspaces] = useState<WsRecord[]>([]);
  const [filterWsId, setFilterWsId] = useState<string | undefined>();

  // 创建/编辑模态框
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<ProjectRecord | null>(null);
  const [form] = Form.useForm<CreateProjectRequest & UpdateProjectRequest>();

  const fetchProjects = (p = page, wsId = filterWsId, size = pageSize) => {
    setLoading(true);
    const params: { offset: number; limit: number; workspace_id?: string } = {
      offset: (p - 1) * size, limit: size,
    };
    if (wsId) params.workspace_id = wsId;
    listProjects(params)
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .finally(() => setLoading(false));
  };

  const fetchWorkspaces = () => {
    listWorkspaces({ offset: 0, limit: 200 })
      .then((res) => setWorkspaces(res.data.items))
      .catch(() => { /* 静默失败 */ });
  };

  useEffect(() => { fetchWorkspaces(); }, []);
  useEffect(() => { fetchProjects(); }, [page, pageSize, filterWsId]);

  // ── 阶段切换 ────────────────────────────────────────────────

  const changeStage = async (id: string, stage: string) => {
    try {
      await updateProjectStage(id, stage);
      message.success("阶段已更新");
      fetchProjects();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "阶段更新失败");
    }
  };

  // ── 创建/编辑 ───────────────────────────────────────────────

  const handleOpenCreate = () => {
    setEditing(null);
    form.resetFields();
    // 如果当前有筛选的工作空间，默认选中
    if (filterWsId) {
      form.setFieldsValue({ workspace_id: filterWsId });
    }
    setModalOpen(true);
  };

  const handleOpenEdit = (record: ProjectRecord) => {
    setEditing(record);
    form.setFieldsValue({
      name: record.name,
      description: record.description ?? "",
      priority: record.priority,
    });
    setModalOpen(true);
  };

  const handleSubmit = async (values: CreateProjectRequest & UpdateProjectRequest) => {
    try {
      if (editing) {
        await updateProject(editing.id, {
          name: values.name,
          description: values.description,
          priority: values.priority,
        });
        message.success("已更新");
      } else {
        await createProject({
          workspace_id: values.workspace_id,
          name: values.name!,
          description: values.description,
        });
        message.success("创建成功");
      }
      setModalOpen(false);
      form.resetFields();
      fetchProjects();
    } catch (err) {
      const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败";
      message.error(msg);
    }
  };

  // ── 删除 ────────────────────────────────────────────────────

  const handleDelete = async (id: string) => {
    try {
      await deleteProject(id);
      message.success("已删除");
      fetchProjects();
    } catch (err) {
      const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败";
      message.error(msg);
    }
  };

  // ── 表格列 ──────────────────────────────────────────────────

  // 工作空间名称映射
  const wsNameMap = new Map(workspaces.map((ws) => [ws.id, ws.name]));

  const columns: ColumnsType<ProjectRecord> = [
    {
      title: "项目名称", dataIndex: "name", key: "name",
      render: (name: string, record) => <Link to={`/projects/${record.id}`}>{name}</Link>,
    },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    {
      title: "工作空间", dataIndex: "workspace_id", key: "workspace_id",
      render: (id: string) => wsNameMap.get(id) || id,
      ellipsis: true,
    },
    {
      title: "阶段", dataIndex: "stage", key: "stage",
      render: (stage: string, record) => (
        canWrite ? (
          <Select
            value={stage}
            size="small"
            style={{ width: 130 }}
            options={STAGE_OPTIONS}
            onChange={(v) => changeStage(record.id, v)}
            optionRender={(option) => (
              <Tag color={STAGE_COLORS[option.value as string]}>{option.label}</Tag>
            )}
          />
        ) : (
          <Tag color={STAGE_COLORS[stage]}>{STAGE_LABELS[stage] || stage}</Tag>
        )
      ),
    },
    {
      title: "优先级", dataIndex: "priority", key: "priority",
      render: (p: string) => <Tag color={PRIORITY_COLORS[p]}>{PRIORITY_LABELS[p] || p}</Tag>,
    },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
    {
      title: "操作", key: "actions",
      render: (_, record) => (
        <Space>
          {canWrite && (
            <Button size="small" onClick={() => handleOpenEdit(record)}>编辑</Button>
          )}
          {canWrite && (
            <Popconfirm
              title="确认删除该项目？"
              description="删除后不可恢复。"
              onConfirm={() => handleDelete(record.id)}
            >
              <Button size="small" danger>删除</Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <Space>
          <h2 style={{ margin: 0 }}>项目管理</h2>
          <Select
            allowClear
            placeholder="按工作空间筛选"
            style={{ width: 200 }}
            value={filterWsId}
            onChange={(v) => { setFilterWsId(v); setPage(1); }}
            options={workspaces.map((ws) => ({ value: ws.id, label: ws.name }))}
          />
        </Space>
        {canWrite && (
          <Button type="primary" icon={<PlusOutlined />} onClick={handleOpenCreate}>
            创建项目
          </Button>
        )}
      </div>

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

      {/* 创建/编辑项目 */}
      <Modal
        title={editing ? "编辑项目" : "创建项目"}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          {!editing && (
            <Form.Item
              name="workspace_id"
              label="工作空间"
              rules={[{ required: true, message: "请选择工作空间" }]}
            >
              <Select
                placeholder="请选择工作空间"
                options={workspaces.map((ws) => ({ value: ws.id, label: ws.name }))}
              />
            </Form.Item>
          )}
          <Form.Item name="name" label="项目名称" rules={[{ required: true, message: "请输入项目名称" }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} />
          </Form.Item>
          {editing && (
            <Form.Item name="priority" label="优先级">
              <Select options={PRIORITY_OPTIONS} />
            </Form.Item>
          )}
        </Form>
      </Modal>
    </div>
  );
}
