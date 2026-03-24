import { Card, Col, Row, Statistic } from "antd";
import { UserOutlined, MessageOutlined, ThunderboltOutlined, AppstoreOutlined } from "@ant-design/icons";

export default function Dashboard() {
  return (
    <div>
      <h2 style={{ marginBottom: 24 }}>Dashboard</h2>
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic title="Total Users" value={0} prefix={<UserOutlined />} />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic title="Active Workspaces" value={0} prefix={<AppstoreOutlined />} />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic title="Total Conversations" value={0} prefix={<MessageOutlined />} />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic title="Active Skills" value={0} prefix={<ThunderboltOutlined />} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 24 }}>
        <Col xs={24} lg={12}>
          <Card title="Recent Activity">
            <p style={{ color: "#999" }}>No recent activity.</p>
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title="System Health">
            <p style={{ color: "#999" }}>All systems operational.</p>
          </Card>
        </Col>
      </Row>
    </div>
  );
}
