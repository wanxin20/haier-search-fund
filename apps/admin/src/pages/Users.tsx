import { useEffect, useState } from "react";
import { Table, Button, Space, Tag, Modal, Form, Input, Select, message, Popconfirm } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type { UserRecord, CreateUserRequest, ApiErrorResponse } from "../types";
import { listUsers, updateUserStatus, deleteUser as deleteUserApi } from "../services/users";
import { register } from "../services/auth";

const ROLE_COLORS: Record<string, string> = {
  super_admin: "red", admin: "blue", group_leader: "purple", developer: "green", user: "default",
};

export default function Users() {
  const [data, setData] = useState<UserRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [createOpen, setCreateOpen] = useState(false);
  const [form] = Form.useForm();

  const fetchUsers = (p = page) => {
    setLoading(true);
    listUsers({ offset: (p - 1) * 20, limit: 20 })
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchUsers(); }, [page]);

  const handleCreate = async (values: CreateUserRequest) => {
    try {
      await register(values);
      message.success("用户创建成功");
      setCreateOpen(false);
      form.resetFields();
      fetchUsers();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "创建失败");
    }
  };

  const toggleStatus = async (id: string, current: string) => {
    const newStatus = current === "active" ? "disabled" : "active";
    await updateUserStatus(id, newStatus);
    message.success(`已${newStatus === "active" ? "启用" : "禁用"}`);
    fetchUsers();
  };

  const deleteUser = async (id: string) => {
    await deleteUserApi(id);
    message.success("已删除");
    fetchUsers();
  };

  const columns: ColumnsType<UserRecord> = [
    { title: "用户名", dataIndex: "username", key: "username" },
    { title: "邮箱", dataIndex: "email", key: "email" },
    { title: "显示名", dataIndex: "display_name", key: "display_name" },
    {
      title: "角色", dataIndex: "role", key: "role",
      render: (role: string) => <Tag color={ROLE_COLORS[role] || "default"}>{role}</Tag>,
    },
    {
      title: "状态", dataIndex: "status", key: "status",
      render: (s: string) => <Tag color={s === "active" ? "green" : "red"}>{s === "active" ? "正常" : "禁用"}</Tag>,
    },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
    {
      title: "操作", key: "actions",
      render: (_, record) => (
        <Space>
          <Button size="small" onClick={() => toggleStatus(record.id, record.status)}>
            {record.status === "active" ? "禁用" : "启用"}
          </Button>
          <Popconfirm title="确认删除？" onConfirm={() => deleteUser(record.id)}>
            <Button size="small" danger>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2>用户管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>创建用户</Button>
      </div>
      <Table
        columns={columns} dataSource={data} rowKey="id" loading={loading}
        pagination={{ current: page, total, pageSize: 20, onChange: setPage }}
      />
      <Modal title="创建用户" open={createOpen} onCancel={() => setCreateOpen(false)} onOk={() => form.submit()} destroyOnClose>
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item name="username" label="用户名" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="email" label="邮箱" rules={[{ required: true, type: "email" }]}><Input /></Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true, min: 6 }]}><Input.Password /></Form.Item>
          <Form.Item name="display_name" label="显示名"><Input /></Form.Item>
          <Form.Item name="role" label="角色" initialValue="user">
            <Select options={[
              { value: "user", label: "普通用户" },
              { value: "developer", label: "开发者" },
              { value: "group_leader", label: "组长" },
              { value: "admin", label: "管理员" },
            ]} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
