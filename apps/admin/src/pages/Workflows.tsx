import { useEffect, useMemo, useState } from "react";
import { Button, Drawer, Empty, Input, Space, Table, Tag, Typography, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { WfDetail, WfRecord, WfStep } from "../types";
import { getWorkflow, listWorkflows } from "../services/workflows";

const { Paragraph, Text } = Typography;

const STATUS_COLORS: Record<string, string> = { draft: "default", active: "green", paused: "orange", archived: "red" };

export default function Workflows() {
  const [data, setData] = useState<WfRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState("");
  const [detail, setDetail] = useState<WfDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    setLoading(true);
    listWorkflows({ limit: 100 })
      .then((res) => setData(res.data.items || []))
      .catch(() => { message.error("加载工作流列表失败"); setData([]); })
      .finally(() => setLoading(false));
  }, []);

  // 前端模糊搜索：名称 / 描述 / 触发类型 / 状态
  const filtered = useMemo(() => {
    const kw = keyword.trim().toLowerCase();
    if (!kw) return data;
    return data.filter((w) =>
      [w.name, w.description, w.trigger_type, w.status, w.user_name]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(kw))
    );
  }, [data, keyword]);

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
    { title: "名称", dataIndex: "name", key: "name" },
    {
      title: "创建人", dataIndex: "user_name", key: "user_name", width: 120,
      render: (v: string | null) => v || <span style={{ color: "#bbb" }}>—</span>,
    },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    { title: "触发类型", dataIndex: "trigger_type", key: "trigger_type", width: 110 },
    {
      title: "状态", dataIndex: "status", key: "status", width: 90,
      render: (s: string) => <Tag color={STATUS_COLORS[s]}>{s}</Tag>,
    },
    { title: "执行次数", dataIndex: "run_count", key: "run_count", width: 90 },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at", width: 180,
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
    {
      title: "操作", key: "action", width: 100, fixed: "right",
      render: (_: unknown, row: WfRecord) => (
        <Button type="link" size="small" onClick={() => openDetail(row.id)}>查看步骤</Button>
      ),
    },
  ];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>工作流</h2>
      <Space style={{ marginBottom: 16 }}>
        <Input.Search
          placeholder="搜索名称 / 创建人 / 描述 / 触发类型 / 状态"
          allowClear
          style={{ width: 360 }}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={setKeyword}
        />
      </Space>
      <Table
        columns={columns}
        dataSource={filtered}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 20, showSizeChanger: true }}
      />

      <Drawer
        title={detail ? `工作流步骤 — ${detail.name}` : "工作流步骤"}
        width={640}
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        destroyOnClose
      >
        {detailLoading && <div>加载中...</div>}
        {!detailLoading && detail && <StepsView steps={detail.steps} />}
      </Drawer>
    </div>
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
            <Text strong>{s.name}</Text>
            <Tag style={{ marginLeft: 8 }}>{s.action}</Tag>
          </div>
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
