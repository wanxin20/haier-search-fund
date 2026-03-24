import { Card, Form, Input, Button, Select, InputNumber, Divider } from "antd";

export default function SystemConfig() {
  return (
    <div>
      <h2 style={{ marginBottom: 24 }}>System Configuration</h2>

      <Card title="LLM Provider Settings" style={{ marginBottom: 24 }}>
        <Form layout="vertical" style={{ maxWidth: 600 }}>
          <Form.Item label="Default Provider">
            <Select
              placeholder="Select provider"
              options={[
                { value: "openai", label: "OpenAI" },
                { value: "anthropic", label: "Anthropic" },
                { value: "custom", label: "Custom Endpoint" },
              ]}
            />
          </Form.Item>
          <Form.Item label="API Base URL">
            <Input placeholder="https://api.openai.com/v1" />
          </Form.Item>
          <Form.Item label="Default Model">
            <Input placeholder="gpt-4o" />
          </Form.Item>
          <Form.Item label="Max Tokens">
            <InputNumber min={1} max={128000} defaultValue={4096} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item label="Temperature">
            <InputNumber min={0} max={2} step={0.1} defaultValue={0.7} style={{ width: "100%" }} />
          </Form.Item>
          <Button type="primary">Save</Button>
        </Form>
      </Card>

      <Card title="Security Settings" style={{ marginBottom: 24 }}>
        <Form layout="vertical" style={{ maxWidth: 600 }}>
          <Form.Item label="JWT Token Expiry (minutes)">
            <InputNumber min={15} max={10080} defaultValue={1440} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item label="Max Login Attempts">
            <InputNumber min={3} max={20} defaultValue={5} style={{ width: "100%" }} />
          </Form.Item>
          <Divider />
          <Button type="primary">Save</Button>
        </Form>
      </Card>

      <Card title="File Storage">
        <Form layout="vertical" style={{ maxWidth: 600 }}>
          <Form.Item label="Storage Backend">
            <Select
              defaultValue="local"
              options={[
                { value: "local", label: "Local Filesystem" },
                { value: "minio", label: "MinIO / S3" },
              ]}
            />
          </Form.Item>
          <Form.Item label="Max Upload Size (MB)">
            <InputNumber min={1} max={1024} defaultValue={100} style={{ width: "100%" }} />
          </Form.Item>
          <Button type="primary">Save</Button>
        </Form>
      </Card>
    </div>
  );
}
