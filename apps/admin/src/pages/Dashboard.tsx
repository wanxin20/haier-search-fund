import { useEffect, useState } from "react";
import { Card, Col, Row, Statistic, Table, Spin, message } from "antd";
import { UserOutlined, ProjectOutlined, ThunderboltOutlined, FileOutlined } from "@ant-design/icons";
import type { DashboardData } from "../types";
import { getDashboard } from "../services/admin";

const STAGE_LABELS: Record<string, string> = {
  pre_investment: "投前", in_investment: "投中",
  post_investment: "投后", closed: "项目结束",
};

export default function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getDashboard().then((res) => setData(res.data)).catch(() => message.error("加载仪表盘失败")).finally(() => setLoading(false));
  }, []);

  if (loading || !data) return <Spin size="large" style={{ display: "block", margin: "100px auto" }} />;

  return (
    <div>
      <h2 style={{ marginBottom: 24 }}>仪表盘</h2>
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card><Statistic title="用户总数" value={data.users} prefix={<UserOutlined />} /></Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card><Statistic title="项目总数" value={data.projects} prefix={<ProjectOutlined />} /></Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card><Statistic title="技能总数" value={data.skills} prefix={<ThunderboltOutlined />} /></Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card><Statistic title="文件总数" value={data.files} prefix={<FileOutlined />} /></Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 24 }}>
        <Col xs={24} lg={12}>
          <Card title="项目阶段分布">
            {Object.entries(data.projects_by_stage || {}).map(([stage, count]) => (
              <div key={stage} style={{ display: "flex", justifyContent: "space-between", padding: "4px 0" }}>
                <span>{STAGE_LABELS[stage] || stage}</span>
                <strong>{count}</strong>
              </div>
            ))}
            {Object.keys(data.projects_by_stage || {}).length === 0 && <span style={{ color: "#999" }}>暂无项目</span>}
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title="最近活动">
            <Table
              dataSource={data.recent_audits}
              rowKey="id"
              size="small"
              pagination={false}
              columns={[
                { title: "操作", dataIndex: "action", key: "action", width: 80 },
                { title: "资源", dataIndex: "resource_type", key: "resource_type", width: 100 },
                { title: "时间", dataIndex: "created_at", key: "created_at", render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-" },
              ]}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
