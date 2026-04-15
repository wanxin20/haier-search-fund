import { useEffect, useState } from "react";
import { Badge, Button, Card, Col, Drawer, Empty, Input, Row, Space, Statistic, Table, Tag, Typography, message } from "antd";
import { SearchOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { WfDetail, WfRecord, WfStep } from "../types";
import { getWorkflow, listWorkflows } from "../services/workflows";

const { Paragraph, Text } = Typography;

const STATUS_COLORS: Record<string, string> = { draft: "default", active: "green", paused: "orange", archived: "red" };
const STATUS_LABELS: Record<string, string> = { draft: "草稿", active: "启用", paused: "暂停", archived: "已归档" };
const TRIGGER_LABELS: Record<string, string> = { manual: "手动", schedule: "定时", event: "事件" };
const TRIGGER_COLORS: Record<string, string> = { manual: "default", schedule: "blue", event: "geekblue" };

export default function Workflows() {
  const [data, setData] = useState<WfRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [keyword, setKeyword] = useState("");
  const [detail, setDetail] = useState<WfDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const fetchData = (p = page, size = pageSize, kw = keyword) => {
    setLoading(true);
    const params: { offset: number; limit: number; keyword?: string } = {
      offset: (p - 1) * size,
      limit: size,
    };
    if (kw.trim()) params.keyword = kw.trim();
    listWorkflows(params)
      .then((res) => {
        setData(res.data.items || []);
        setTotal(res.data.total || 0);
      })
      .catch(() => { message.error("加载工作流列表失败"); setData([]); })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    const t = setTimeout(() => fetchData(page, pageSize, keyword), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, keyword]);

  const openDetail = (id: string) => {
    setDrawerOpen(true);
    setDetail(null);
    setDetailLoading(true);
    getWorkflow(id)
      .then((res) => setDetail(res.data))
      .catch(() => message.error("加载工作流详情失败"))
      .finally(() => setDetailLoading(false));
  };

  const columns: ColumnsType<WfRecord> = [
    {
      title: "名称 / 描述",
      key: "name_desc",
      render: (_: unknown, row: WfRecord) => (
        <div>
          <div style={{ fontWeight: 500 }}>{row.name}</div>
          {row.description && (
            <div style={{ color: "#888", fontSize: 12, marginTop: 2 }}>
              <Text ellipsis style={{ maxWidth: 360 }}>{row.description}</Text>
            </div>
          )}
        </div>
      ),
    },
    {
      title: "创建人", dataIndex: "user_name", key: "user_name", width: 120,
      render: (v: string | null) => v || <span style={{ color: "#bbb" }}>—</span>,
    },
    {
      title: "触发",
      key: "trigger",
      width: 180,
      render: (_: unknown, row: WfRecord) => (
        <Space size={4} direction="vertical" style={{ lineHeight: 1.4 }}>
          <Tag color={TRIGGER_COLORS[row.trigger_type] || "default"}>
            {TRIGGER_LABELS[row.trigger_type] || row.trigger_type}
          </Tag>
          {row.trigger_summary && (
            <Text code style={{ fontSize: 12 }}>{row.trigger_summary}</Text>
          )}
        </Space>
      ),
    },
    {
      title: "状态", dataIndex: "status", key: "status", width: 90,
      render: (s: string) => <Tag color={STATUS_COLORS[s]}>{STATUS_LABELS[s] || s}</Tag>,
    },
    {
      title: "步骤", dataIndex: "step_count", key: "step_count", width: 80,
      render: (c?: number) => <Badge count={c ?? 0} showZero color={c ? "#1677ff" : "#d9d9d9"} />,
    },
    { title: "执行次数", dataIndex: "run_count", key: "run_count", width: 90 },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at", width: 170,
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
    {
      title: "操作", key: "action", width: 100, fixed: "right",
      render: (_: unknown, row: WfRecord) => (
        <Button type="link" size="small" onClick={() => openDetail(row.id)}>查看详情</Button>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>工作流</h2>
        <Input
          placeholder="搜索名称 / 描述 / 创建人"
          allowClear
          prefix={<SearchOutlined />}
          style={{ width: 320 }}
          value={keyword}
          onChange={(e) => { setKeyword(e.target.value); setPage(1); }}
        />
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
            if (size !== pageSize) { setPageSize(size); setPage(1); }
            else { setPage(p); }
          },
        }}
      />

      <Drawer
        title={detail ? `工作流详情 — ${detail.name}` : "工作流详情"}
        width={720}
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        destroyOnClose
      >
        {detailLoading && <div>加载中...</div>}
        {!detailLoading && detail && <DetailView detail={detail} />}
      </Drawer>
    </div>
  );
}

function DetailView({ detail }: { detail: WfDetail }) {
  const steps = detail.steps || [];
  const attachmentSteps = steps.filter((s) => s.requires_attachment).length;

  return (
    <Space direction="vertical" size="middle" style={{ width: "100%" }}>
      {/* 概览卡片 */}
      <Card size="small">
        <Row gutter={16}>
          <Col span={6}><Statistic title="步骤数" value={steps.length} /></Col>
          <Col span={6}><Statistic title="执行次数" value={detail.run_count ?? 0} /></Col>
          <Col span={6}><Statistic title="需附件步骤" value={attachmentSteps} /></Col>
          <Col span={6}>
            <div style={{ color: "rgba(0,0,0,0.45)", fontSize: 14 }}>状态</div>
            <div style={{ marginTop: 4 }}>
              <Tag color={STATUS_COLORS[detail.status]}>{STATUS_LABELS[detail.status] || detail.status}</Tag>
            </div>
          </Col>
        </Row>
      </Card>

      {/* 触发配置 */}
      <Card size="small" title="触发配置">
        <Space>
          <Tag color={TRIGGER_COLORS[detail.trigger_type] || "default"}>
            {TRIGGER_LABELS[detail.trigger_type] || detail.trigger_type}
          </Tag>
          {detail.trigger_config?.cron && <Text code>cron: {detail.trigger_config.cron}</Text>}
          {detail.trigger_config?.event_type && <Text code>event: {detail.trigger_config.event_type}</Text>}
          {detail.trigger_type === "manual" && <Text type="secondary">无自动触发配置</Text>}
        </Space>
      </Card>

      {/* 来源 */}
      {(detail.source_session_id || detail.source_project_id) && (
        <Card size="small" title="来源">
          {detail.source_session_id && <div><Text type="secondary">会话 ID：</Text><Text code>{detail.source_session_id}</Text></div>}
          {detail.source_project_id && <div><Text type="secondary">项目 ID：</Text><Text code>{detail.source_project_id}</Text></div>}
        </Card>
      )}

      {/* 步骤列表 */}
      <Card size="small" title={`步骤列表（${steps.length}）`}>
        <StepsView steps={steps} />
      </Card>
    </Space>
  );
}

function StepsView({ steps }: { steps: WfStep[] | null }) {
  if (!steps || steps.length === 0) return <Empty description="该工作流暂无步骤" />;
  return (
    <Space direction="vertical" size="middle" style={{ width: "100%" }}>
      {steps.map((s, idx) => (
        <div key={s.id || idx} style={{ border: "1px solid #f0f0f0", borderRadius: 6, padding: 12 }}>
          <div style={{ marginBottom: 8 }}>
            <Tag color="blue">步骤 {idx + 1}</Tag>
            {s.name && <Text strong>{s.name}</Text>}
            {s.action && <Tag style={{ marginLeft: 8 }}>{s.action}</Tag>}
            {s.requires_attachment && <Tag color="orange" style={{ marginLeft: 8 }}>需附件</Tag>}
          </div>
          {s.content && (
            <Paragraph style={{ marginBottom: 6 }}>
              <Text type="secondary">指令内容：</Text>
              <div style={{ whiteSpace: "pre-wrap" }}>{s.content}</div>
            </Paragraph>
          )}
          {s.note && (
            <div style={{ marginTop: 4 }}>
              <Text type="secondary">备注：</Text>
              <Text>{s.note}</Text>
            </div>
          )}
          {s.system_prompt && (
            <Paragraph style={{ marginBottom: 6 }}>
              <Text type="secondary">System Prompt：</Text>
              <div style={{ whiteSpace: "pre-wrap" }}>{s.system_prompt}</div>
            </Paragraph>
          )}
          {s.model && <div><Text type="secondary">模型：</Text>{s.model}</div>}
          {s.max_turns != null && <div><Text type="secondary">最大轮次：</Text>{s.max_turns}</div>}
          {s.tools?.length ? <div><Text type="secondary">工具：</Text>{s.tools.join(", ")}</div> : null}
          {s.skills?.length ? <div><Text type="secondary">技能：</Text>{s.skills.join(", ")}</div> : null}
          {s.mcp_servers?.length ? <div><Text type="secondary">MCP：</Text>{s.mcp_servers.join(", ")}</div> : null}
          {s.params && Object.keys(s.params).length > 0 && (
            <div style={{ marginTop: 6 }}>
              <Text type="secondary">参数：</Text>
              <pre style={{ background: "#fafafa", padding: 8, borderRadius: 4, margin: "4px 0 0", fontSize: 12 }}>
                {JSON.stringify(s.params, null, 2)}
              </pre>
            </div>
          )}
        </div>
      ))}
    </Space>
  );
}
