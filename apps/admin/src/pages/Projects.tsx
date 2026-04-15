import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Table, Tag, Select, Button, Space, Modal, Form, Input, Popconfirm, message,
  Drawer, List, Avatar,
} from "antd";
import { PlusOutlined, SearchOutlined, TeamOutlined, UserOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type {
  ProjectRecord, ApiErrorResponse, ProjectMember,
  CreateProjectRequest, UpdateProjectRequest, UserRecord,
} from "../types";
import {
  listProjects, createProject, updateProject, deleteProject, updateProjectStage,
  listProjectMembers, addProjectMember, removeProjectMember,
} from "../services/projects";
import { listUsers } from "../services/users";
import { useAuth } from "../contexts/AuthContext";

const STAGE_LABELS: Record<string, string> = {
  pre_investment: "投前", in_investment: "投中",
  post_investment: "投后", closed: "项目结束",
};

const STAGE_COLORS: Record<string, string> = {
  pre_investment: "blue", in_investment: "orange",
  post_investment: "green", closed: "default",
};

const STAGE_OPTIONS = Object.entries(STAGE_LABELS).map(([value, label]) => ({ value, label }));

const PRIORITY_LABELS: Record<string, string> = { low: "低", medium: "中", high: "高", urgent: "紧急" };
const PRIORITY_COLORS: Record<string, string> = { low: "default", medium: "blue", high: "orange", urgent: "red" };
const PRIORITY_OPTIONS = Object.entries(PRIORITY_LABELS).map(([value, label]) => ({ value, label }));

export default function Projects() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("project:write");
  const canManageMembers = hasPermission("project:manage_members");

  const [data, setData] = useState<ProjectRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState("");

  // 创建/编辑模态框
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<ProjectRecord | null>(null);
  const [form] = Form.useForm<CreateProjectRequest & UpdateProjectRequest>();

  // 成员管理
  const [memberDrawerOpen, setMemberDrawerOpen] = useState(false);
  const [memberProjectId, setMemberProjectId] = useState<string>("");
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [membersLoading, setMembersLoading] = useState(false);
  const [addMemberModalOpen, setAddMemberModalOpen] = useState(false);
  const [allUsers, setAllUsers] = useState<UserRecord[]>([]);
  const [selectedUserId, setSelectedUserId] = useState<string | undefined>();
  const [submitSaving, setSubmitSaving] = useState(false);
  const [addMemberSaving, setAddMemberSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const fetchProjects = (p = page, size = pageSize, kw = keyword) => {
    setLoading(true);
    const params: { offset: number; limit: number; keyword?: string } = {
      offset: (p - 1) * size, limit: size,
    };
    if (kw.trim()) params.keyword = kw.trim();
    listProjects(params)
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .catch(() => message.error("加载项目列表失败"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    const t = setTimeout(() => fetchProjects(page, pageSize, keyword), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, keyword]);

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
    setSubmitSaving(true);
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
    } finally {
      setSubmitSaving(false);
    }
  };

  // ── 删除 ────────────────────────────────────────────────────

  const handleDelete = async (id: string) => {
    setDeletingId(id);
    try {
      await deleteProject(id);
      message.success("已删除");
      fetchProjects();
    } catch (err) {
      const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败";
      message.error(msg);
    } finally {
      setDeletingId(null);
    }
  };

  // ── 成员管理 ───────────────────────────────────────────────

  const openMemberDrawer = (projectId: string) => {
    setMemberProjectId(projectId);
    setMemberDrawerOpen(true);
    fetchMembers(projectId);
  };

  const fetchMembers = (projectId: string) => {
    setMembersLoading(true);
    listProjectMembers(projectId)
      .then((res) => setMembers(res.data.items))
      .finally(() => setMembersLoading(false));
  };

  const openAddMemberModal = () => {
    setSelectedUserId(undefined);
    // 获取所有用户（排除已有成员）
    listUsers({ offset: 0, limit: 200 })
      .then((res) => {
        const existingIds = new Set(members.map((m) => m.user_id));
        setAllUsers(res.data.items.filter((u: UserRecord) => !existingIds.has(u.id) && u.status !== "disabled"));
      })
      .catch(() => message.error("加载用户列表失败"));
    setAddMemberModalOpen(true);
  };

  const handleAddMember = async () => {
    if (!selectedUserId) return;
    setAddMemberSaving(true);
    try {
      await addProjectMember(memberProjectId, selectedUserId);
      message.success("已添加成员");
      setAddMemberModalOpen(false);
      fetchMembers(memberProjectId);
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "添加失败");
    } finally {
      setAddMemberSaving(false);
    }
  };

  const handleRemoveMember = async (userId: string) => {
    try {
      await removeProjectMember(memberProjectId, userId);
      message.success("已移除成员");
      fetchMembers(memberProjectId);
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "移除失败");
    }
  };

  // ── 表格列 ──────────────────────────────────────────────────

  const columns: ColumnsType<ProjectRecord> = [
    {
      title: "项目名称", dataIndex: "name", key: "name",
      render: (name: string, record) => <Link to={`/projects/${record.id}`}>{name}</Link>,
    },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    {
      title: "成员", dataIndex: "member_count", key: "member_count", width: 80,
      render: (count: number) => `${count ?? 0} 人`,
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
          <Button size="small" icon={<TeamOutlined />} onClick={() => openMemberDrawer(record.id)}>
            成员
          </Button>
          {canWrite && (
            <Button size="small" onClick={() => handleOpenEdit(record)}>编辑</Button>
          )}
          {canWrite && (
            <Popconfirm
              title="确认删除该项目？"
              description="删除后不可恢复。"
              okText="确认"
              cancelText="取消"
              onConfirm={() => handleDelete(record.id)}
            >
              <Button size="small" danger loading={deletingId === record.id}>删除</Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>项目管理</h2>
        <Space>
          <Input
            placeholder="搜索项目名称 / 描述"
            allowClear
            prefix={<SearchOutlined />}
            style={{ width: 280 }}
            value={keyword}
            onChange={(e) => { setKeyword(e.target.value); setPage(1); }}
          />
          {canWrite && (
            <Button type="primary" icon={<PlusOutlined />} onClick={handleOpenCreate}>
              创建项目
            </Button>
          )}
        </Space>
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
        confirmLoading={submitSaving}
        okText="确定"
        cancelText="取消"
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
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

      {/* 成员管理抽屉 */}
      <Drawer
        title="项目成员管理"
        open={memberDrawerOpen}
        onClose={() => setMemberDrawerOpen(false)}
        width={400}
        extra={
          canManageMembers && (
            <Button type="primary" size="small" icon={<PlusOutlined />} onClick={openAddMemberModal}>
              添加成员
            </Button>
          )
        }
      >
        <List
          loading={membersLoading}
          dataSource={members}
          renderItem={(item) => (
            <List.Item
              actions={
                canManageMembers && item.role !== "owner"
                  ? [
                      <Popconfirm
                        key="remove"
                        title="确认移除该成员？"
                        okText="确认"
                        cancelText="取消"
                        onConfirm={() => handleRemoveMember(item.user_id)}
                      >
                        <Button size="small" danger>移除</Button>
                      </Popconfirm>,
                    ]
                  : []
              }
            >
              <List.Item.Meta
                avatar={<Avatar icon={<UserOutlined />} />}
                title={
                  <Space>
                    {item.display_name || item.username}
                    <Tag color={item.role === "owner" ? "gold" : "default"}>
                      {item.role === "owner" ? "组长" : "成员"}
                    </Tag>
                  </Space>
                }
                description={item.username}
              />
            </List.Item>
          )}
        />
      </Drawer>

      {/* 添加成员模态框 */}
      <Modal
        title="添加项目成员"
        open={addMemberModalOpen}
        onCancel={() => setAddMemberModalOpen(false)}
        onOk={handleAddMember}
        confirmLoading={addMemberSaving}
        okText="确定"
        cancelText="取消"
        okButtonProps={{ disabled: !selectedUserId }}
      >
        <Select
          showSearch
          placeholder="搜索并选择用户"
          style={{ width: "100%" }}
          value={selectedUserId}
          onChange={setSelectedUserId}
          filterOption={(input, option) =>
            (option?.label as string)?.toLowerCase().includes(input.toLowerCase())
          }
          options={allUsers.map((u) => ({
            value: u.id,
            label: `${u.display_name || u.username} (${u.username})`,
          }))}
        />
      </Modal>
    </div>
  );
}
