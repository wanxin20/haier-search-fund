import { useEffect, useState } from "react";
import {
  Table,
  Button,
  Space,
  Tag,
  Switch,
  Modal,
  Form,
  Input,
  InputNumber,
  Radio,
  message,
  Typography,
  Popconfirm,
} from "antd";
import { PlusOutlined, SearchOutlined, DeleteOutlined, EditOutlined, MinusCircleOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { McpServiceRecord, McpServiceCreateRequest, McpServiceToolItem } from "../types/mcpService";
import {
  listMcpServices,
  createMcpService,
  updateMcpService,
  deleteMcpService,
  discoverMcpTools,
  listMcpTools,
} from "../services/mcpServices";

const { Text, Paragraph } = Typography;
const { TextArea } = Input;

/** 类型标签颜色 */
const TYPE_COLORS: Record<string, string> = {
  sse: "blue",
  streamable_http: "geekblue",
  stdio: "purple",
};

export default function McpServices() {
  const [data, setData] = useState<McpServiceRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [discoveringId, setDiscoveringId] = useState<string | null>(null);
  const [form] = Form.useForm();
  const [serviceType, setServiceType] = useState<string>("sse");
  const [submitSaving, setSubmitSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [keyword, setKeyword] = useState("");

  // ── 数据加载 ────────────────────────────────────────────────

  const fetchData = async (kw = keyword) => {
    setLoading(true);
    try {
      const params: { keyword?: string } = {};
      if (kw.trim()) params.keyword = kw.trim();
      const res = await listMcpServices(params);
      setData(res.data.items);
      setTotal(res.data.total);
    } catch {
      message.error("加载 MCP 服务列表失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(() => fetchData(keyword), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [keyword]);

  // ── 操作处理 ────────────────────────────────────────────────

  const handleCreate = () => {
    setEditingId(null);
    setServiceType("sse");
    form.resetFields();
    form.setFieldsValue({ type: "sse", is_enabled: true, sort_order: 0, headers: [], env: [], args: [] });
    setModalOpen(true);
  };

  const handleEdit = (record: McpServiceRecord) => {
    setEditingId(record.id);
    setServiceType(record.type);
    form.resetFields();
    form.setFieldsValue({
      ...record,
      headers: record.headers ? Object.entries(record.headers).map(([key, value]) => ({ key, value })) : [],
      env: record.env ? Object.entries(record.env).map(([key, value]) => ({ key, value })) : [],
      args: record.args?.map((v) => ({ value: v })) || [],
    });
    setModalOpen(true);
  };

  const handleSubmit = async () => {
    setSubmitSaving(true);
    try {
      const values = await form.validateFields();

      // 转换 headers: [{key, value}] → {key: value}
      if (values.headers?.length) {
        const headers: Record<string, string> = {};
        for (const h of values.headers) {
          if (h.key?.trim()) headers[h.key.trim()] = h.value || "";
        }
        values.headers = Object.keys(headers).length ? headers : undefined;
      } else {
        values.headers = undefined;
      }

      // 转换 env: [{key, value}] → {key: value}
      if (values.env?.length) {
        const env: Record<string, string> = {};
        for (const e of values.env) {
          if (e.key?.trim()) env[e.key.trim()] = e.value || "";
        }
        values.env = Object.keys(env).length ? env : undefined;
      } else {
        values.env = undefined;
      }

      // 转换 args: [{value}] → [value]
      if (values.args?.length) {
        values.args = values.args.map((a: { value: string }) => a.value).filter(Boolean);
        if (!values.args.length) values.args = undefined;
      } else {
        values.args = undefined;
      }

      if (editingId) {
        await updateMcpService(editingId, values);
        message.success("更新成功");
      } else {
        const res = await createMcpService(values as McpServiceCreateRequest);
        message.success("创建成功");
        // HTTP 类（SSE / Streamable HTTP）创建后自动触发工具发现
        if (values.type === "sse" || values.type === "streamable_http") {
          try {
            const disc = await discoverMcpTools(res.data.id);
            message.success(`自动发现 ${disc.data.discovered} 个工具`);
          } catch {
            // 工具发现失败不影响创建结果
          }
        }
      }
      setModalOpen(false);
      fetchData();
    } catch (err) {
      const error = err as { response?: { data?: { detail?: string } } };
      if (error.response?.data?.detail) {
        message.error(error.response.data.detail);
      }
    } finally {
      setSubmitSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    setDeletingId(id);
    try {
      await deleteMcpService(id);
      message.success("删除成功");
      fetchData();
    } catch {
      message.error("删除失败");
    } finally {
      setDeletingId(null);
    }
  };

  const handleToggleEnabled = async (id: string, enabled: boolean) => {
    setTogglingId(id);
    try {
      await updateMcpService(id, { is_enabled: enabled });
      message.success(enabled ? "已启用" : "已禁用");
      fetchData();
    } catch {
      message.error("操作失败");
    } finally {
      setTogglingId(null);
    }
  };

  const handleDiscover = async (id: string) => {
    setDiscoveringId(id);
    try {
      const res = await discoverMcpTools(id);
      message.success(`发现 ${res.data.discovered} 个工具`);
      fetchData();
    } catch (err) {
      const error = err as { response?: { data?: { detail?: string } } };
      message.error(error.response?.data?.detail || "工具发现失败，请检查服务配置");
    } finally {
      setDiscoveringId(null);
    }
  };

  // ── 展开行：工具列表 ───────────────────────────────────────

  const expandedRowRender = (record: McpServiceRecord) => {
    const toolColumns: ColumnsType<McpServiceToolItem> = [
      {
        title: "工具名称",
        dataIndex: "tool_name",
        width: 200,
        render: (name: string) => <Text code>{name}</Text>,
      },
      {
        title: "功能描述",
        dataIndex: "description",
        ellipsis: true,
      },
      {
        title: "入参定义",
        dataIndex: "input_schema",
        width: 300,
        render: (schema: Record<string, unknown> | null) =>
          schema ? (
            <Paragraph ellipsis={{ rows: 2, expandable: true }} style={{ marginBottom: 0, fontSize: 12 }}>
              <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>{JSON.stringify(schema, null, 2)}</pre>
            </Paragraph>
          ) : (
            <Text type="secondary">-</Text>
          ),
      },
    ];

    return <ExpandedTools serviceId={record.id} toolCount={record.tool_count} columns={toolColumns} />;
  };

  // ── 表格列定义 ─────────────────────────────────────────────

  const columns: ColumnsType<McpServiceRecord> = [
    {
      title: "服务名称",
      dataIndex: "name",
      width: 160,
    },
    {
      title: "标识符",
      dataIndex: "slug",
      width: 160,
      render: (slug: string) => <Text code>{slug}</Text>,
    },
    {
      title: "类型",
      dataIndex: "type",
      width: 80,
      render: (type: string) => <Tag color={TYPE_COLORS[type] || "default"}>{type.toUpperCase()}</Tag>,
    },
    {
      title: "工具数",
      dataIndex: "tool_count",
      width: 80,
      render: (count: number) => <Tag color={count > 0 ? "blue" : "default"}>{count}</Tag>,
    },
    {
      title: "状态",
      dataIndex: "is_enabled",
      width: 80,
      render: (enabled: boolean, record: McpServiceRecord) => (
        <Switch
          checked={enabled}
          size="small"
          loading={togglingId === record.id}
          onChange={(checked) => handleToggleEnabled(record.id, checked)}
        />
      ),
    },
    {
      title: "描述",
      dataIndex: "description",
      ellipsis: true,
    },
    {
      title: "更新时间",
      dataIndex: "updated_at",
      render: (t: string | null) => (t ? new Date(t).toLocaleString("zh-CN") : "-"),
    },
    {
      title: "操作",
      width: 280,
      render: (_: unknown, record: McpServiceRecord) => (
        <Space size="small">
          <Button
            type="link"
            size="small"
            icon={<SearchOutlined />}
            loading={discoveringId === record.id}
            onClick={() => handleDiscover(record.id)}
          >
            发现工具
          </Button>
          <Button type="link" size="small" icon={<EditOutlined />} onClick={() => handleEdit(record)}>
            编辑
          </Button>
          <Popconfirm
            title="确认删除此 MCP 服务？"
            okText="确认"
            cancelText="取消"
            onConfirm={() => handleDelete(record.id)}
          >
            <Button type="link" size="small" danger icon={<DeleteOutlined />} loading={deletingId === record.id}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  // ── 渲染 ───────────────────────────────────────────────────

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>MCP 服务管理</h2>
        <Space>
          <Input
            placeholder="搜索服务名称 / 标识符 / 描述"
            allowClear
            prefix={<SearchOutlined />}
            style={{ width: 280 }}
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
          />
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>
            新增 MCP 服务
          </Button>
        </Space>
      </div>

      <Table
        rowKey="id"
        columns={columns}
        dataSource={data}
        loading={loading}
        expandable={{
          expandedRowRender,
          rowExpandable: (record) => record.tool_count > 0,
        }}
        pagination={{ total, pageSize: 50, showTotal: (t) => `共 ${t} 个服务` }}
      />

      {/* ── 创建/编辑弹窗 ────────────────────────────────────── */}
      <Modal
        title={editingId ? "编辑 MCP 服务" : "新增 MCP 服务"}
        open={modalOpen}
        onOk={handleSubmit}
        onCancel={() => setModalOpen(false)}
        confirmLoading={submitSaving}
        okText="保存"
        cancelText="取消"
        width={640}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="服务名称" rules={[{ required: true, message: "请输入服务名称" }]}>
            <Input placeholder="如：鲸准数据" maxLength={128} />
          </Form.Item>

          <Form.Item
            name="slug"
            label="标识符"
            rules={[
              { required: true, message: "请输入标识符" },
              { pattern: /^[a-z0-9][a-z0-9-]*$/, message: "仅允许小写字母、数字和连字符" },
            ]}
            extra="用作 haier engine 配置中的 key，创建后不可修改"
          >
            <Input placeholder="如：jingdata-mcp" maxLength={64} disabled={!!editingId} />
          </Form.Item>

          <Form.Item name="type" label="连接类型" rules={[{ required: true }]}>
            <Radio.Group onChange={(e) => setServiceType(e.target.value)}>
              <Radio value="sse">SSE</Radio>
              <Radio value="streamable_http">Streamable HTTP</Radio>
              <Radio value="stdio">STDIO</Radio>
            </Radio.Group>
          </Form.Item>

          <Form.Item name="description" label="描述">
            <TextArea rows={4} placeholder="服务功能描述" />
          </Form.Item>

          {/* ── HTTP 类（SSE / Streamable HTTP）字段 ─────────── */}
          {(serviceType === "sse" || serviceType === "streamable_http") && (
            <>
              <Form.Item name="url" label="端点 URL" rules={[{ required: true, message: "请输入端点 URL" }]}>
                <Input
                  placeholder={serviceType === "sse" ? "https://mcp.example.com/sse" : "https://mcp.example.com/mcp"}
                />
              </Form.Item>

              <Form.Item label="请求头">
                <Form.List name="headers">
                  {(fields, { add, remove }) => (
                    <>
                      {fields.map(({ key, name, ...restField }) => (
                        <Space key={key} style={{ display: "flex", marginBottom: 8 }} align="baseline">
                          <Form.Item {...restField} name={[name, "key"]} noStyle>
                            <Input placeholder="Header 名称" style={{ width: 180 }} />
                          </Form.Item>
                          <Form.Item {...restField} name={[name, "value"]} noStyle>
                            <Input placeholder="Header 值" style={{ width: 300 }} />
                          </Form.Item>
                          <MinusCircleOutlined onClick={() => remove(name)} />
                        </Space>
                      ))}
                      <Button type="dashed" onClick={() => add()} block icon={<PlusOutlined />}>
                        添加请求头
                      </Button>
                    </>
                  )}
                </Form.List>
              </Form.Item>
            </>
          )}

          {/* ── STDIO 字段 ────────────────────────────────────── */}
          {serviceType === "stdio" && (
            <>
              <Form.Item name="command" label="启动命令" rules={[{ required: true, message: "请输入启动命令" }]}>
                <Input placeholder="如：npx" />
              </Form.Item>

              <Form.Item label="命令参数">
                <Form.List name="args">
                  {(fields, { add, remove }) => (
                    <>
                      {fields.map(({ key, name, ...restField }) => (
                        <Space key={key} style={{ display: "flex", marginBottom: 8 }} align="baseline">
                          <Form.Item {...restField} name={[name, "value"]} noStyle>
                            <Input placeholder="参数值" style={{ width: 400 }} />
                          </Form.Item>
                          <MinusCircleOutlined onClick={() => remove(name)} />
                        </Space>
                      ))}
                      <Button type="dashed" onClick={() => add()} block icon={<PlusOutlined />}>
                        添加参数
                      </Button>
                    </>
                  )}
                </Form.List>
              </Form.Item>

              <Form.Item label="环境变量">
                <Form.List name="env">
                  {(fields, { add, remove }) => (
                    <>
                      {fields.map(({ key, name, ...restField }) => (
                        <Space key={key} style={{ display: "flex", marginBottom: 8 }} align="baseline">
                          <Form.Item {...restField} name={[name, "key"]} noStyle>
                            <Input placeholder="变量名" style={{ width: 180 }} />
                          </Form.Item>
                          <Form.Item {...restField} name={[name, "value"]} noStyle>
                            <Input placeholder="变量值" style={{ width: 300 }} />
                          </Form.Item>
                          <MinusCircleOutlined onClick={() => remove(name)} />
                        </Space>
                      ))}
                      <Button type="dashed" onClick={() => add()} block icon={<PlusOutlined />}>
                        添加环境变量
                      </Button>
                    </>
                  )}
                </Form.List>
              </Form.Item>
            </>
          )}

          <Space>
            <Form.Item name="sort_order" label="排序权重">
              <InputNumber min={0} />
            </Form.Item>
            <Form.Item name="is_enabled" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
        </Form>
      </Modal>
    </div>
  );
}

// ── 展开行子组件：异步加载工具列表 ─────────────────────────────

function ExpandedTools({
  serviceId,
  toolCount,
  columns,
}: {
  serviceId: string;
  toolCount: number;
  columns: ColumnsType<McpServiceToolItem>;
}) {
  const [tools, setTools] = useState<McpServiceToolItem[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (toolCount <= 0) return;
    setLoading(true);
    listMcpTools(serviceId)
      .then((res) => setTools(res.data))
      .catch(() => message.error("加载工具列表失败"))
      .finally(() => setLoading(false));
  }, [serviceId, toolCount]);

  return <Table rowKey="id" columns={columns} dataSource={tools} loading={loading} pagination={false} size="small" />;
}
