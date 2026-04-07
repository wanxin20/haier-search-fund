import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Button, Form, Input, InputNumber, Modal, Popconfirm, Space, Switch,
  Table, message,
} from "antd";
import { ArrowLeftOutlined, PlusOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type { SkillCategoryItem, ApiErrorResponse } from "../types";
import {
  getCategories,
  createCategory,
  updateCategory,
  deleteCategory,
} from "../services/skills";

export default function SkillCategories() {
  const navigate = useNavigate();
  const [data, setData] = useState<SkillCategoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [form] = Form.useForm();

  /** 加载分类列表（含已禁用） */
  const fetchCategories = () => {
    setLoading(true);
    getCategories(true)
      .then((res) => setData(res.data.categories))
      .catch(() => message.error("加载分类列表失败"))
      .finally(() => setLoading(false));
  };

  useEffect(fetchCategories, []);

  /** 打开新增弹窗 */
  const handleAdd = () => {
    setEditingId(null);
    form.resetFields();
    form.setFieldsValue({ sort_order: 0 });
    setModalOpen(true);
  };

  /** 打开编辑弹窗 */
  const handleEdit = (record: SkillCategoryItem) => {
    setEditingId(record.id!);
    form.setFieldsValue({
      code: record.code,
      label: record.label,
      sort_order: record.sort_order,
    });
    setModalOpen(true);
  };

  /** 保存（新增/编辑） */
  const handleSave = async () => {
    try {
      const values = await form.validateFields();
      setSaving(true);
      if (editingId) {
        await updateCategory(editingId, values);
        message.success("分类已更新");
      } else {
        await createCategory(values);
        message.success("分类已创建");
      }
      setModalOpen(false);
      fetchCategories();
    } catch (err) {
      if ((err as AxiosError)?.response) {
        message.error(
          (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
        );
      }
    } finally {
      setSaving(false);
    }
  };

  /** 切换启用/禁用 */
  const handleToggleActive = async (record: SkillCategoryItem) => {
    try {
      await updateCategory(record.id!, { is_active: !record.is_active });
      message.success(record.is_active ? "已禁用" : "已启用");
      fetchCategories();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    }
  };

  /** 删除 */
  const handleDelete = async (id: string) => {
    try {
      await deleteCategory(id);
      message.success("分类已删除");
      fetchCategories();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败",
      );
    }
  };

  const columns: ColumnsType<SkillCategoryItem> = [
    { title: "排序", dataIndex: "sort_order", key: "sort_order", width: 80 },
    { title: "标识(code)", dataIndex: "code", key: "code", width: 150 },
    { title: "显示名称", dataIndex: "label", key: "label", width: 150 },
    {
      title: "状态",
      dataIndex: "is_active",
      key: "is_active",
      width: 100,
      render: (active: boolean, record) => (
        <Switch
          checked={active}
          checkedChildren="启用"
          unCheckedChildren="禁用"
          onChange={() => handleToggleActive(record)}
        />
      ),
    },
    {
      title: "操作",
      key: "actions",
      width: 160,
      render: (_, record) => (
        <Space>
          <Button size="small" onClick={() => handleEdit(record)}>
            编辑
          </Button>
          <Popconfirm title="确认删除此分类？" okText="确认" cancelText="取消" onConfirm={() => handleDelete(record.id!)}>
            <Button size="small" danger>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/skills")}>
            返回
          </Button>
          <h2 style={{ margin: 0 }}>技能分类管理</h2>
        </Space>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>
          新增分类
        </Button>
      </div>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={false}
      />

      <Modal
        title={editingId ? "编辑分类" : "新增分类"}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSave}
        confirmLoading={saving}
        okText="保存"
        cancelText="取消"
      >
        <Form form={form} layout="vertical">
          <Form.Item
            name="code"
            label="分类标识(code)"
            rules={[
              { required: true, message: "请输入分类标识" },
              { pattern: /^[a-z0-9_-]+$/, message: "仅支持小写字母、数字、下划线、连字符" },
            ]}
          >
            <Input placeholder="如 analysis" disabled={!!editingId} />
          </Form.Item>
          <Form.Item
            name="label"
            label="显示名称"
            rules={[{ required: true, message: "请输入显示名称" }]}
          >
            <Input placeholder="如 数据分析" />
          </Form.Item>
          <Form.Item name="sort_order" label="排序权重（越小越靠前）">
            <InputNumber style={{ width: "100%" }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
