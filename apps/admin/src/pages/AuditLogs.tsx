import { useEffect, useState } from "react";
import { Table, Select, Space, Modal, Button, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { AuditRecord } from "../types";
import { listAuditLogs } from "../services/admin";

export default function AuditLogs() {
  const [data, setData] = useState<AuditRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [action, setAction] = useState<string | undefined>();
  const [resourceType, setResourceType] = useState<string | undefined>();
  const [detailModal, setDetailModal] = useState<{ open: boolean; data: Record<string, unknown> | null }>({ open: false, data: null });

  const fetch = (p = page, size = pageSize) => {
    setLoading(true);
    listAuditLogs({ offset: (p - 1) * size, limit: size, action, resource_type: resourceType })
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .catch(() => message.error("加载审计日志失败"))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetch(); }, [page, pageSize, action, resourceType]);

  const columns: ColumnsType<AuditRecord> = [
    { title: "操作", dataIndex: "action", key: "action", width: 80 },
    { title: "资源类型", dataIndex: "resource_type", key: "resource_type", width: 100 },
    { title: "资源 ID", dataIndex: "resource_id", key: "resource_id", ellipsis: true },
    { title: "用户账号", dataIndex: "username", key: "username", ellipsis: true },
    { title: "IP", dataIndex: "ip_address", key: "ip_address", width: 120 },
    {
      title: "时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
    {
      title: "详情", key: "detail",
      render: (_, record) => (
        <Button size="small" onClick={() => setDetailModal({ open: true, data: record.detail })}>
          查看
        </Button>
      ),
    },
  ];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>审计日志</h2>
      <Space style={{ marginBottom: 16 }}>
        <Select
          placeholder="操作类型" allowClear style={{ width: 200 }}
          options={[
            { value: "POST", label: "POST" },
            { value: "PUT", label: "PUT" },
            { value: "PATCH", label: "PATCH" },
            { value: "DELETE", label: "DELETE" },
            { value: "LOGIN_SUCCESS", label: "登录成功" },
            { value: "LOGIN_FAILED", label: "登录失败" },
            { value: "SSO_LOGIN_SUCCESS", label: "SSO登录成功" },
            { value: "SSO_LOGIN_FAILED", label: "SSO登录失败" },
            { value: "SSO_PASSWORD_LOGIN_SUCCESS", label: "SSO密码登录成功" },
            { value: "SSO_PASSWORD_LOGIN_FAILED", label: "SSO密码登录失败" },
            { value: "CONFIG_UPDATE", label: "配置更新" },
            { value: "KNOWLEDGE_INDEX_DELETE", label: "知识库索引删除" },
            { value: "MCP_SERVICE_CREATE", label: "MCP服务创建" },
            { value: "MCP_SERVICE_DELETE", label: "MCP服务删除" },
            { value: "STAGE_CHANGE", label: "阶段变更" },
            { value: "SKILL_REVIEW", label: "技能审核" },
            { value: "SKILL_PUBLISH", label: "技能发布" },
            { value: "SKILL_ARCHIVE", label: "技能下架" },
            { value: "USER_UPDATE", label: "用户更新" },
            { value: "USER_DELETE", label: "用户删除" },
            { value: "USER_STATUS_CHANGE", label: "用户状态变更" },
            { value: "USER_ROLE_CHANGE", label: "用户角色变更" },
            { value: "USER_PASSWORD_RESET", label: "用户密码重置" },
          ]}
          onChange={setAction}
        />
        <Select
          placeholder="资源类型" allowClear style={{ width: 140 }}
          options={[
            { value: "auth", label: "认证" },
            { value: "users", label: "用户" },
            { value: "projects", label: "项目" },
            { value: "knowledge", label: "知识库" },
            { value: "skills", label: "技能" },
            { value: "mcp_services", label: "MCP服务" },
            { value: "workflows", label: "工作流" },
            { value: "admin", label: "管理" },
            { value: "config", label: "配置" },
            { value: "sso", label: "SSO" },
          ]}
          onChange={setResourceType}
        />
      </Space>
      <Table
        columns={columns} dataSource={data} rowKey="id" loading={loading}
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
      <Modal title="详情" open={detailModal.open} onCancel={() => setDetailModal({ open: false, data: null })} footer={null}>
        <pre style={{ maxHeight: 400, overflow: "auto" }}>{JSON.stringify(detailModal.data, null, 2)}</pre>
      </Modal>
    </div>
  );
}
