import { useEffect, useState } from "react";
import { Table, Button, Space, Tag, Modal, Form, Input, Select, message } from "antd";
import { PlusOutlined, SearchOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type { UserRecord, CreateUserRequest, UpdateUserRequest, ApiErrorResponse } from "../types";
import { listUsers, updateUser, updateUserStatus, resetPassword } from "../services/users";
import { register } from "../services/auth";
import { useAuth } from "../contexts/AuthContext";

const ROLE_COLORS: Record<string, string> = {
  super_admin: "red",
  admin: "blue",
  group_leader: "purple",
  developer: "green",
  user: "default",
};

const ROLE_LABELS: Record<string, string> = {
  super_admin: "超级管理员",
  admin: "管理员",
  group_leader: "组长",
  developer: "开发者",
  user: "普通用户",
};

const ROLE_OPTIONS = [
  { value: "user", label: "普通用户" },
  { value: "developer", label: "开发者" },
  { value: "group_leader", label: "组长" },
  { value: "admin", label: "管理员" },
];
const CREATE_ROLE_OPTIONS = [{ value: "admin", label: "管理员" }];

export default function Users() {
  const { user: currentUser } = useAuth();
  const isSuperAdmin = currentUser?.role === "super_admin";

  const [data, setData] = useState<UserRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState("");

  // 创建用户
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm] = Form.useForm<CreateUserRequest>();

  // 编辑用户
  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<UserRecord | null>(null);
  const [editForm] = Form.useForm<UpdateUserRequest>();

  // 重置密码
  const [resetPwdOpen, setResetPwdOpen] = useState(false);
  const [resetTarget, setResetTarget] = useState<UserRecord | null>(null);
  const [resetForm] = Form.useForm<{ new_password: string }>();

  // loading 状态
  const [createSaving, setCreateSaving] = useState(false);
  const [editSaving, setEditSaving] = useState(false);
  const [resetSaving, setResetSaving] = useState(false);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const fetchUsers = (p = page, size = pageSize, kw = keyword) => {
    setLoading(true);
    const params: { offset: number; limit: number; keyword?: string } = {
      offset: (p - 1) * size,
      limit: size,
    };
    if (kw.trim()) params.keyword = kw.trim();
    listUsers(params)
      .then((res) => {
        setData(res.data.items);
        setTotal(res.data.total);
      })
      .catch(() => message.error("加载用户列表失败"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    const t = setTimeout(() => fetchUsers(page, pageSize, keyword), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, keyword]);

  // ── 创建 ────────────────────────────────────────────────────

  const handleCreate = async (values: CreateUserRequest) => {
    setCreateSaving(true);
    try {
      await register(values);
      message.success("用户创建成功");
      setCreateOpen(false);
      createForm.resetFields();
      fetchUsers();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "创建失败");
    } finally {
      setCreateSaving(false);
    }
  };

  // ── 编辑 ────────────────────────────────────────────────────

  const handleOpenEdit = (record: UserRecord) => {
    setEditing(record);
    editForm.setFieldsValue({
      display_name: record.display_name ?? "",
      email: record.email,
      role: record.role,
    });
    setEditOpen(true);
  };

  const handleEdit = async (values: UpdateUserRequest) => {
    if (!editing) return;
    setEditSaving(true);
    try {
      await updateUser(editing.id, values);
      message.success("已更新");
      setEditOpen(false);
      editForm.resetFields();
      fetchUsers();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "更新失败");
    } finally {
      setEditSaving(false);
    }
  };

  // ── 重置密码 ────────────────────────────────────────────────

  const handleOpenResetPwd = (record: UserRecord) => {
    setResetTarget(record);
    resetForm.resetFields();
    setResetPwdOpen(true);
  };

  const handleResetPwd = async (values: { new_password: string }) => {
    if (!resetTarget) return;
    setResetSaving(true);
    try {
      await resetPassword(resetTarget.id, { new_password: values.new_password });
      message.success("密码已重置");
      setResetPwdOpen(false);
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "重置失败");
    } finally {
      setResetSaving(false);
    }
  };

  // ── 启用/禁用 ──────────────────────────────────────────────

  const toggleStatus = async (id: string, current: string) => {
    setTogglingId(id);
    const newStatus = current === "active" ? "disabled" : "active";
    try {
      await updateUserStatus(id, newStatus);
      message.success(`已${newStatus === "active" ? "启用" : "禁用"}`);
      fetchUsers();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败");
    } finally {
      setTogglingId(null);
    }
  };

  // ── 表格列 ──────────────────────────────────────────────────

  const columns: ColumnsType<UserRecord> = [
    { title: "用户名", dataIndex: "username", key: "username" },
    { title: "邮箱", dataIndex: "email", key: "email" },
    { title: "显示名", dataIndex: "display_name", key: "display_name" },
    {
      title: "角色",
      dataIndex: "role",
      key: "role",
      render: (role: string) => <Tag color={ROLE_COLORS[role] || "default"}>{ROLE_LABELS[role] || role}</Tag>,
    },
    {
      title: "状态",
      dataIndex: "status",
      key: "status",
      render: (s: string) => <Tag color={s === "active" ? "green" : "red"}>{s === "active" ? "正常" : "禁用"}</Tag>,
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      key: "created_at",
      render: (v: string) => (v ? new Date(v).toLocaleString("zh-CN") : "-"),
    },
    {
      title: "操作",
      key: "actions",
      render: (_, record) => {
        const isSuperAdmin = record.role === "super_admin";
        return (
          <Space>
            <Button size="small" onClick={() => handleOpenEdit(record)}>
              编辑
            </Button>
            <Button size="small" onClick={() => handleOpenResetPwd(record)}>
              重置密码
            </Button>
            {!isSuperAdmin && (
              <Button
                size="small"
                loading={togglingId === record.id}
                onClick={() => toggleStatus(record.id, record.status)}
              >
                {record.status === "active" ? "禁用" : "启用"}
              </Button>
            )}
          </Space>
        );
      },
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>用户管理</h2>
        <Space>
          <Input
            placeholder="搜索用户名 / 邮箱 / 显示名"
            allowClear
            prefix={<SearchOutlined />}
            style={{ width: 280 }}
            value={keyword}
            onChange={(e) => { setKeyword(e.target.value); setPage(1); }}
          />
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
            创建用户
          </Button>
        </Space>
      </div>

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
            if (size !== pageSize) {
              setPageSize(size);
              setPage(1);
            } else {
              setPage(p);
            }
          },
        }}
      />

      {/* 创建用户 */}
      <Modal
        title="创建用户"
        open={createOpen}
        onCancel={() => setCreateOpen(false)}
        onOk={() => createForm.submit()}
        confirmLoading={createSaving}
        okText="创建"
        cancelText="取消"
        destroyOnClose
      >
        <Form form={createForm} layout="vertical" onFinish={handleCreate}>
          <Form.Item name="username" label="用户名" rules={[{ required: true, message: "请输入用户名" }]}>
            <Input />
          </Form.Item>
          <Form.Item name="email" label="邮箱" rules={[{ required: true, type: "email", message: "请输入有效邮箱" }]}>
            <Input />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true, min: 6, message: "密码至少 6 位" }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="display_name" label="显示名">
            <Input />
          </Form.Item>
          <Form.Item name="role" label="角色" initialValue="admin">
            <Select options={CREATE_ROLE_OPTIONS} />
          </Form.Item>
        </Form>
      </Modal>

      {/* 编辑用户 */}
      <Modal
        title={`编辑用户 — ${editing?.username ?? ""}`}
        open={editOpen}
        onCancel={() => setEditOpen(false)}
        onOk={() => editForm.submit()}
        confirmLoading={editSaving}
        okText="保存"
        cancelText="取消"
        destroyOnClose
      >
        <Form form={editForm} layout="vertical" onFinish={handleEdit}>
          <Form.Item name="display_name" label="显示名">
            <Input />
          </Form.Item>
          <Form.Item name="email" label="邮箱" rules={[{ required: true, type: "email", message: "请输入有效邮箱" }]}>
            <Input />
          </Form.Item>
          {isSuperAdmin && editing?.id !== currentUser?.id && (
            <Form.Item name="role" label="角色">
              <Select options={ROLE_OPTIONS} />
            </Form.Item>
          )}
        </Form>
      </Modal>

      {/* 重置密码 */}
      <Modal
        title={`重置密码 — ${resetTarget?.username ?? ""}`}
        open={resetPwdOpen}
        onCancel={() => setResetPwdOpen(false)}
        onOk={() => resetForm.submit()}
        confirmLoading={resetSaving}
        okText="确认"
        cancelText="取消"
        destroyOnClose
      >
        <Form form={resetForm} layout="vertical" onFinish={handleResetPwd}>
          <Form.Item name="new_password" label="新密码" rules={[{ required: true, min: 6, message: "密码至少 6 位" }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item
            name="confirm_password"
            label="确认密码"
            dependencies={["new_password"]}
            rules={[
              { required: true, message: "请再次输入密码" },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  if (!value || getFieldValue("new_password") === value) return Promise.resolve();
                  return Promise.reject(new Error("两次输入的密码不一致"));
                },
              }),
            ]}
          >
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
