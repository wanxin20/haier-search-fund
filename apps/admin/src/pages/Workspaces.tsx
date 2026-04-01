import { useEffect, useMemo, useState } from "react";
import {
  Table, Button, Space, Tag, Modal, Form, Input, message, Popconfirm,
  Drawer, List, Avatar, Tooltip,
} from "antd";
import { PlusOutlined, TeamOutlined, UserOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type {
  WsRecord, WorkspaceMember, CreateWorkspaceRequest, UpdateWorkspaceRequest, ApiErrorResponse,
} from "../types";
import {
  listWorkspaces, createWorkspace, updateWorkspace, deleteWorkspace,
  listMembers, addMember, removeMember,
} from "../services/workspaces";
import { listUsers } from "../services/users";
import type { UserRecord } from "../types";
import { useAuth } from "../contexts/AuthContext";

const MEMBER_ROLE_LABELS: Record<string, string> = {
  owner: "组长",
  member: "成员",
};

const MEMBER_ROLE_COLORS: Record<string, string> = {
  owner: "blue",
  member: "green",
};

export default function Workspaces() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("workspace:write");
  const canManageMembers = hasPermission("workspace:manage_members");

  const [data, setData] = useState<WsRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  // 创建/编辑工作空间
  const [wsModalOpen, setWsModalOpen] = useState(false);
  const [editingWs, setEditingWs] = useState<WsRecord | null>(null);
  const [wsForm] = Form.useForm<CreateWorkspaceRequest & UpdateWorkspaceRequest>();

  // 成员管理抽屉
  const [memberDrawerOpen, setMemberDrawerOpen] = useState(false);
  const [currentWs, setCurrentWs] = useState<WsRecord | null>(null);
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [membersLoading, setMembersLoading] = useState(false);

  // 添加成员模态框
  const [addMemberOpen, setAddMemberOpen] = useState(false);
  const [allUsers, setAllUsers] = useState<UserRecord[]>([]);
  const [selectedUserId, setSelectedUserId] = useState<string>("");
  const [addMemberLoading, setAddMemberLoading] = useState(false);
  const [memberSearchText, setMemberSearchText] = useState("");

  const fetchWorkspaces = (p = page, size = pageSize) => {
    setLoading(true);
    listWorkspaces({ offset: (p - 1) * size, limit: size })
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchWorkspaces(); }, [page, pageSize]);

  // ── 工作空间 CRUD ──────────────────────────────────────────

  const handleOpenCreate = () => {
    setEditingWs(null);
    wsForm.resetFields();
    setWsModalOpen(true);
  };

  const handleOpenEdit = (ws: WsRecord) => {
    setEditingWs(ws);
    wsForm.setFieldsValue({ name: ws.name, description: ws.description ?? "" });
    setWsModalOpen(true);
  };

  const handleWsSubmit = async (values: CreateWorkspaceRequest & UpdateWorkspaceRequest) => {
    try {
      if (editingWs) {
        await updateWorkspace(editingWs.id, values);
        message.success("已更新");
      } else {
        await createWorkspace(values);
        message.success("创建成功");
      }
      setWsModalOpen(false);
      wsForm.resetFields();
      fetchWorkspaces();
    } catch (err) {
      const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败";
      message.error(msg);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteWorkspace(id);
      message.success("已删除");
      fetchWorkspaces();
    } catch (err) {
      const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败";
      message.error(msg);
    }
  };

  // ── 成员管理 ──────────────────────────────────────────────

  const openMemberDrawer = async (ws: WsRecord) => {
    setCurrentWs(ws);
    setMemberDrawerOpen(true);
    setMembersLoading(true);
    try {
      const res = await listMembers(ws.id);
      setMembers(res.data.items);
    } catch {
      message.error("加载成员列表失败");
    } finally {
      setMembersLoading(false);
    }
  };

  const handleOpenAddMember = async () => {
    setAddMemberOpen(true);
    setSelectedUserId("");
    setMemberSearchText("");
    if (allUsers.length === 0) {
      try {
        const res = await listUsers({ offset: 0, limit: 200 });
        setAllUsers(res.data.items);
      } catch {
        message.error("加载用户列表失败");
      }
    }
  };

  const handleAddMember = async () => {
    if (!selectedUserId || !currentWs) return;
    setAddMemberLoading(true);
    try {
      await addMember(currentWs.id, selectedUserId);
      message.success("已添加成员");
      setAddMemberOpen(false);
      // 刷新成员列表
      const res = await listMembers(currentWs.id);
      setMembers(res.data.items);
      // 刷新工作空间列表（更新成员数）
      fetchWorkspaces();
    } catch (err) {
      const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "添加失败";
      message.error(msg);
    } finally {
      setAddMemberLoading(false);
    }
  };

  const handleRemoveMember = async (userId: string) => {
    if (!currentWs) return;
    try {
      await removeMember(currentWs.id, userId);
      message.success("已移除");
      setMembers((prev) => prev.filter((m) => m.user_id !== userId));
      fetchWorkspaces();
    } catch (err) {
      const msg = (err as AxiosError<ApiErrorResponse>).response?.data?.message || "移除失败";
      message.error(msg);
    }
  };

  // 过滤出可添加的用户（排除已是成员的，且支持搜索）
  const availableUsers = useMemo(() => {
    const memberUserIds = new Set(members.map((m) => m.user_id));
    let filtered = allUsers.filter((u) => !memberUserIds.has(u.id));
    if (memberSearchText) {
      const lower = memberSearchText.toLowerCase();
      filtered = filtered.filter(
        (u) =>
          u.username.toLowerCase().includes(lower) ||
          u.display_name?.toLowerCase().includes(lower)
      );
    }
    return filtered;
  }, [members, allUsers, memberSearchText]);

  // ── 表格列 ────────────────────────────────────────────────

  const columns: ColumnsType<WsRecord> = [
    { title: "名称", dataIndex: "name", key: "name" },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    {
      title: "成员数", dataIndex: "member_count", key: "member_count",
      render: (v: number | null) => v ?? "-",
      width: 80,
    },
    { title: "所有者 ID", dataIndex: "owner_id", key: "owner_id", ellipsis: true },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
    {
      title: "操作", key: "actions",
      render: (_, record) => (
        <Space>
          {canManageMembers && (
            <Button size="small" icon={<TeamOutlined />} onClick={() => openMemberDrawer(record)}>
              成员
            </Button>
          )}
          {canWrite && (
            <Button size="small" onClick={() => handleOpenEdit(record)}>编辑</Button>
          )}
          {canWrite && (
            <Popconfirm
              title="确认删除该工作空间？"
              description="删除后其下所有项目将一并删除，不可恢复。"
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
        <h2>工作空间管理</h2>
        {canWrite && (
          <Button type="primary" icon={<PlusOutlined />} onClick={handleOpenCreate}>
            创建工作空间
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

      {/* 创建/编辑工作空间 */}
      <Modal
        title={editingWs ? "编辑工作空间" : "创建工作空间"}
        open={wsModalOpen}
        onCancel={() => setWsModalOpen(false)}
        onOk={() => wsForm.submit()}
        destroyOnClose
      >
        <Form form={wsForm} layout="vertical" onFinish={handleWsSubmit}>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: "请输入名称" }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>

      {/* 成员管理抽屉 */}
      <Drawer
        title={`成员管理 — ${currentWs?.name ?? ""}`}
        open={memberDrawerOpen}
        onClose={() => setMemberDrawerOpen(false)}
        width={460}
        extra={
          canManageMembers && (
            <Button type="primary" icon={<PlusOutlined />} onClick={handleOpenAddMember}>
              添加成员
            </Button>
          )
        }
      >
        <List
          loading={membersLoading}
          dataSource={members}
          renderItem={(m) => (
            <List.Item
              actions={[
                m.role !== "owner" && canManageMembers ? (
                  <Popconfirm
                    key="remove"
                    title={`确认移除 ${m.username}？`}
                    onConfirm={() => handleRemoveMember(m.user_id)}
                  >
                    <Button size="small" danger>移除</Button>
                  </Popconfirm>
                ) : (
                  <Tooltip key="owner-tip" title="组长不可被移除">
                    <Button size="small" disabled>移除</Button>
                  </Tooltip>
                ),
              ]}
            >
              <List.Item.Meta
                avatar={<Avatar icon={<UserOutlined />} />}
                title={
                  <Space>
                    {m.display_name || m.username}
                    <Tag color={MEMBER_ROLE_COLORS[m.role]}>{MEMBER_ROLE_LABELS[m.role]}</Tag>
                  </Space>
                }
                description={`加入时间：${m.joined_at ? new Date(m.joined_at).toLocaleString("zh-CN") : "-"}`}
              />
            </List.Item>
          )}
        />
      </Drawer>

      {/* 添加成员 */}
      <Modal
        title="添加成员"
        open={addMemberOpen}
        onCancel={() => setAddMemberOpen(false)}
        onOk={handleAddMember}
        confirmLoading={addMemberLoading}
        okText="添加"
      >
        <Form layout="vertical">
          <Form.Item label="选择用户" required>
            <Input.Search
              placeholder="搜索用户名或显示名"
              style={{ marginBottom: 8 }}
              value={memberSearchText}
              onChange={(e) => { setMemberSearchText(e.target.value); setSelectedUserId(""); }}
              onSearch={(val) => { setMemberSearchText(val); setSelectedUserId(""); }}
            />
            <List
              style={{ maxHeight: 240, overflowY: "auto", border: "1px solid #f0f0f0", borderRadius: 4 }}
              dataSource={availableUsers}
              renderItem={(u) => (
                <List.Item
                  style={{
                    cursor: "pointer",
                    padding: "8px 12px",
                    background: selectedUserId === u.id ? "#e6f4ff" : undefined,
                  }}
                  onClick={() => setSelectedUserId(u.id)}
                >
                  <Space>
                    <Avatar size="small" icon={<UserOutlined />} />
                    <span>{u.display_name || u.username}</span>
                    <Tag>{u.role}</Tag>
                  </Space>
                </List.Item>
              )}
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
