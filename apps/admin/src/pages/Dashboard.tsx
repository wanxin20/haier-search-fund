import { useEffect, useState } from "react";
import { Card, Col, Row, Statistic, Table, Spin } from "antd";
import { UserOutlined, AppstoreOutlined, ProjectOutlined, ThunderboltOutlined, FileOutlined } from "@ant-design/icons";
import api from "../services/api";

interface DashboardData {
  users: number;
  workspaces: number;
  projects: number;
  projects_by_stage: Record<string, number>;
  files: number;
  skills: number;
  skills_by_status: Record<string, number>;
  memories: number;
  workflows: number;
  recent_audits: { id: string; action: string; resource_type: string; resource_id: string | null; created_at: string | null }[];
}

const STAGE_LABELS: Record<string, string> = {
  research: "立项调研", screening: "初筛通过", due_diligence: "深度尽调",
  investment_review: "投决会审", signing: "签约交割", post_investment: "投后管理",
};

export default function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/admin/dashboard").then((res) => setData(res.data)).finally(() => setLoading(false));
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
          <Card><Statistic title="工作空间" value={data.workspaces} prefix={<AppstoreOutlined />} /></Card>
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
