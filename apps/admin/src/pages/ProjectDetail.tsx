import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Tabs, Tag, Table, Tree, Timeline, Button, Descriptions, Spin, message, Empty,
  List, Avatar, Space, Tooltip, Popconfirm,
} from "antd";
import {
  ArrowLeftOutlined, DeleteOutlined, FileOutlined, FolderOutlined, ShareAltOutlined,
  UserOutlined,
} from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { DataNode } from "antd/es/tree";
import type { AxiosError } from "axios";
import type {
  ProjectRecord, FileTreeNode, IndexStatusItem, MemoryRecord, WfRecord,
  TimelineEvent, ProjectMember, ApiErrorResponse,
} from "../types";
import { getProject, getProjectTimeline, listProjectMembers } from "../services/projects";
import { getFileTree, shareFileToProject, deleteFile } from "../services/files";
import { getIndexStatus } from "../services/knowledge";
import { listMemories } from "../services/memory";
import { listWorkflows } from "../services/workflows";
import { useAuth } from "../contexts/AuthContext";

// ── 常量映射 ──────────────────────────────────────────────────

const STAGE_LABELS: Record<string, string> = {
  research: "立项调研", screening: "初筛通过", due_diligence: "深度尽调",
  investment_review: "投决会审", signing: "签约交割", post_investment: "投后管理",
};
const STAGE_COLORS: Record<string, string> = {
  research: "blue", screening: "green", due_diligence: "orange",
  investment_review: "purple", signing: "magenta", post_investment: "cyan",
};
const PRIORITY_LABELS: Record<string, string> = { low: "低", medium: "中", high: "高", urgent: "紧急" };
const PRIORITY_COLORS: Record<string, string> = { low: "default", medium: "blue", high: "orange", urgent: "red" };

const INDEX_STATUS_LABELS: Record<string, string> = {
  pending: "待索引", processing: "索引中", completed: "已完成", failed: "失败",
};
const INDEX_STATUS_COLORS: Record<string, string> = {
  pending: "default", processing: "processing", completed: "success", failed: "error",
};

const TRIGGER_TYPE_LABELS: Record<string, string> = { manual: "手动", schedule: "定时", event: "事件" };
const WF_STATUS_LABELS: Record<string, string> = { draft: "草稿", active: "启用", paused: "暂停", archived: "归档" };
const WF_STATUS_COLORS: Record<string, string> = { draft: "default", active: "success", paused: "warning", archived: "" };

// ── 文件大小格式化 ────────────────────────────────────────────

function formatSize(bytes: number | null): string {
  if (bytes == null) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// ── 文件树 → Ant Design Tree 数据 ────────────────────────────

function toTreeData(
  nodes: FileTreeNode[],
  options?: {
    onShare?: (id: string) => void;
    onDelete?: (id: string) => void;
    currentUserId?: string;
  },
): DataNode[] {
  return nodes.map((n) => {
    let titleContent: React.ReactNode = `${n.name}${n.type === "file" && n.size != null ? ` (${formatSize(n.size)})` : ""}`;

    if (n.type === "file") {
      const tags: React.ReactNode[] = [];
      if (n.visibility === "personal") {
        tags.push(<Tag key="personal" color="blue" style={{ marginLeft: 8 }}>个人</Tag>);
        if (n.shared_file_id) {
          tags.push(<Tag key="shared" color="green" style={{ marginLeft: 4 }}>已共享</Tag>);
        }
      }
      if (n.shared_from_id) {
        tags.push(<Tag key="from" color="cyan" style={{ marginLeft: 4 }}>来自共享</Tag>);
      }

      const actions: React.ReactNode[] = [];
      // 个人文件且未共享 → 显示共享按钮
      if (n.visibility === "personal" && !n.shared_file_id && options?.onShare) {
        actions.push(
          <Tooltip key="share" title="共享到项目">
            <Button type="link" size="small" icon={<ShareAltOutlined />} onClick={() => options.onShare!(n.id)} />
          </Tooltip>
        );
      }
      // 删除按钮
      if (options?.onDelete) {
        actions.push(
          <Popconfirm key="delete" title="确认删除此文件？" onConfirm={() => options.onDelete!(n.id)}>
            <Button type="link" size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        );
      }

      titleContent = (
        <span>
          {n.name} {n.size != null && <span style={{ color: "#999" }}>({formatSize(n.size)})</span>}
          {tags}
          {actions}
        </span>
      );
    }

    return {
      key: n.id,
      title: titleContent,
      icon: n.type === "directory" ? <FolderOutlined /> : <FileOutlined />,
      children: n.children ? toTreeData(n.children, options) : undefined,
      isLeaf: n.type === "file",
    };
  });
}

// ── 主组件 ────────────────────────────────────────────────────

export default function ProjectDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user, hasPermission } = useAuth();

  const [project, setProject] = useState<ProjectRecord | null>(null);
  const [loading, setLoading] = useState(true);

  // 成员
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [membersLoading, setMembersLoading] = useState(false);

  // Tab 数据
  const [fileTree, setFileTree] = useState<FileTreeNode[]>([]);
  const [filesLoading, setFilesLoading] = useState(false);

  const [indexStatus, setIndexStatus] = useState<IndexStatusItem[]>([]);
  const [indexLoading, setIndexLoading] = useState(false);

  const [memories, setMemories] = useState<MemoryRecord[]>([]);
  const [memoriesLoading, setMemoriesLoading] = useState(false);

  const [workflows, setWorkflows] = useState<WfRecord[]>([]);
  const [workflowsLoading, setWorkflowsLoading] = useState(false);

  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [timelineLoading, setTimelineLoading] = useState(false);

  // ── 加载项目基本信息 ────────────────────────────────────────

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getProject(id)
      .then((res) => setProject(res.data))
      .catch(() => message.error("加载项目信息失败"))
      .finally(() => setLoading(false));
  }, [id]);

  // ── 成员加载 ───────────────────────────────────────────────

  const loadMembers = () => {
    if (!id) return;
    setMembersLoading(true);
    listProjectMembers(id)
      .then((res) => setMembers(res.data.items))
      .finally(() => setMembersLoading(false));
  };

  // ── Tab 数据加载 ────────────────────────────────────────────

  const loadFiles = () => {
    if (!id) return;
    setFilesLoading(true);
    getFileTree(id)
      .then((res) => setFileTree(res.data))
      .catch(() => message.error("加载文件列表失败"))
      .finally(() => setFilesLoading(false));
  };

  const loadIndex = () => {
    if (!id || indexStatus.length > 0) return;
    setIndexLoading(true);
    getIndexStatus(id)
      .then((res) => setIndexStatus(res.data))
      .catch(() => message.error("加载索引状态失败"))
      .finally(() => setIndexLoading(false));
  };

  const loadMemories = () => {
    if (!id || memories.length > 0) return;
    setMemoriesLoading(true);
    listMemories(id, { limit: 200 })
      .then((res) => setMemories(res.data.items))
      .catch(() => message.error("加载记忆列表失败"))
      .finally(() => setMemoriesLoading(false));
  };

  const loadWorkflows = () => {
    if (!id || workflows.length > 0) return;
    setWorkflowsLoading(true);
    listWorkflows({ limit: 200, project_id: id })
      .then((res) => setWorkflows(res.data.items))
      .catch(() => message.error("加载工作流失败"))
      .finally(() => setWorkflowsLoading(false));
  };

  const loadTimeline = () => {
    if (!id || timeline.length > 0) return;
    setTimelineLoading(true);
    getProjectTimeline(id)
      .then((res) => setTimeline(res.data.events))
      .catch(() => message.error("加载时间线失败"))
      .finally(() => setTimelineLoading(false));
  };

  // 默认加载文件 Tab
  useEffect(() => { loadFiles(); }, [id]);

  const handleTabChange = (key: string) => {
    if (key === "files") loadFiles();
    else if (key === "knowledge") loadIndex();
    else if (key === "memory") loadMemories();
    else if (key === "workflows") loadWorkflows();
    else if (key === "timeline") loadTimeline();
    else if (key === "members") loadMembers();
  };

  // ── 文件共享 ───────────────────────────────────────────────

  const handleShareFile = async (fileId: string) => {
    try {
      await shareFileToProject(fileId);
      message.success("已共享到项目");
      loadFiles();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "共享失败");
    }
  };

  // ── 文件删除 ───────────────────────────────────────────────

  const handleDeleteFile = async (fileId: string) => {
    try {
      await deleteFile(fileId);
      message.success("文件已删除");
      loadFiles();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败");
    }
  };

  const isAdmin = hasPermission("project:write");

  // ── 知识库表格列 ────────────────────────────────────────────

  const indexColumns: ColumnsType<IndexStatusItem> = [
    { title: "文件名", dataIndex: "file_name", key: "file_name", ellipsis: true },
    { title: "类型", dataIndex: "mime_type", key: "mime_type", width: 160, render: (v) => v || "-" },
    { title: "内容类型", dataIndex: "content_type", key: "content_type", width: 120 },
    {
      title: "状态", dataIndex: "status", key: "status", width: 100,
      render: (s: string) => <Tag color={INDEX_STATUS_COLORS[s]}>{INDEX_STATUS_LABELS[s] || s}</Tag>,
    },
    { title: "分块数", dataIndex: "chunk_count", key: "chunk_count", width: 80 },
    {
      title: "错误信息", dataIndex: "error_message", key: "error_message", ellipsis: true,
      render: (v) => v || "-",
    },
  ];

  // ── 记忆表格列 ──────────────────────────────────────────────

  const memoryColumns: ColumnsType<MemoryRecord> = [
    { title: "Key", dataIndex: "key", key: "key", width: 200, ellipsis: true },
    {
      title: "分类", dataIndex: "category", key: "category", width: 100,
      render: (c: string) => <Tag>{c}</Tag>,
    },
    { title: "内容", dataIndex: "content", key: "content", ellipsis: true },
    { title: "版本", dataIndex: "version", key: "version", width: 60 },
    {
      title: "更新时间", dataIndex: "updated_at", key: "updated_at", width: 180,
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
  ];

  // ── 工作流表格列 ────────────────────────────────────────────

  const workflowColumns: ColumnsType<WfRecord> = [
    { title: "名称", dataIndex: "name", key: "name" },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    {
      title: "触发方式", dataIndex: "trigger_type", key: "trigger_type", width: 100,
      render: (t: string) => TRIGGER_TYPE_LABELS[t] || t,
    },
    {
      title: "状态", dataIndex: "status", key: "status", width: 80,
      render: (s: string) => <Tag color={WF_STATUS_COLORS[s]}>{WF_STATUS_LABELS[s] || s}</Tag>,
    },
    { title: "运行次数", dataIndex: "run_count", key: "run_count", width: 90 },
    {
      title: "最后运行", dataIndex: "last_run_at", key: "last_run_at", width: 180,
      render: (v: string | null) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
  ];

  // ── 文件树分类 ─────────────────────────────────────────────

  const projectFiles = fileTree.filter((f) => f.type === "directory" || f.visibility === "project");
  const personalFiles = fileTree.filter((f) => f.type === "file" && f.visibility === "personal");

  // ── 渲染 ────────────────────────────────────────────────────

  if (loading) return <Spin style={{ display: "block", margin: "80px auto" }} size="large" />;
  if (!project) return <Empty description="项目不存在" />;

  return (
    <div>
      <Button
        type="link"
        icon={<ArrowLeftOutlined />}
        onClick={() => navigate("/projects")}
        style={{ padding: 0, marginBottom: 16 }}
      >
        返回项目列表
      </Button>

      {/* 项目信息卡片 */}
      <Card style={{ marginBottom: 16 }}>
        <Descriptions column={3}>
          <Descriptions.Item label="项目名称">{project.name}</Descriptions.Item>
          <Descriptions.Item label="阶段">
            <Tag color={STAGE_COLORS[project.stage]}>{STAGE_LABELS[project.stage] || project.stage}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="优先级">
            <Tag color={PRIORITY_COLORS[project.priority]}>{PRIORITY_LABELS[project.priority] || project.priority}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="成员数">{project.member_count ?? 0} 人</Descriptions.Item>
          <Descriptions.Item label="创建时间">
            {project.created_at ? new Date(project.created_at).toLocaleString("zh-CN") : "-"}
          </Descriptions.Item>
          <Descriptions.Item label="更新时间">
            {project.updated_at ? new Date(project.updated_at).toLocaleString("zh-CN") : "-"}
          </Descriptions.Item>
          {project.description && (
            <Descriptions.Item label="描述" span={3}>{project.description}</Descriptions.Item>
          )}
        </Descriptions>
      </Card>

      {/* Tab 内容区 */}
      <Card>
        <Tabs defaultActiveKey="files" onChange={handleTabChange} items={[
          {
            key: "files",
            label: "项目文件",
            children: filesLoading ? (
              <Spin style={{ display: "block", margin: "40px auto" }} />
            ) : projectFiles.length === 0 ? (
              <Empty description="暂无项目文件" />
            ) : (
              <Tree
                showIcon
                defaultExpandAll
                treeData={toTreeData(projectFiles, {
                  onDelete: isAdmin ? handleDeleteFile : undefined,
                })}
              />
            ),
          },
          {
            key: "personal",
            label: "我的文件",
            children: filesLoading ? (
              <Spin style={{ display: "block", margin: "40px auto" }} />
            ) : personalFiles.length === 0 ? (
              <Empty description="暂无个人文件" />
            ) : (
              <Tree
                showIcon
                defaultExpandAll
                treeData={toTreeData(personalFiles, {
                  onShare: handleShareFile,
                  onDelete: isAdmin ? handleDeleteFile : undefined,
                  currentUserId: user?.id,
                })}
              />
            ),
          },
          {
            key: "knowledge",
            label: "知识库",
            children: (
              <Table
                columns={indexColumns}
                dataSource={indexStatus}
                rowKey="file_id"
                loading={indexLoading}
                pagination={false}
                locale={{ emptyText: "暂无索引记录" }}
              />
            ),
          },
          {
            key: "memory",
            label: "记忆",
            children: (
              <Table
                columns={memoryColumns}
                dataSource={memories}
                rowKey="id"
                loading={memoriesLoading}
                pagination={false}
                locale={{ emptyText: "暂无记忆" }}
              />
            ),
          },
          {
            key: "workflows",
            label: "工作流",
            children: (
              <Table
                columns={workflowColumns}
                dataSource={workflows}
                rowKey="id"
                loading={workflowsLoading}
                pagination={false}
                locale={{ emptyText: "暂无工作流" }}
              />
            ),
          },
          {
            key: "members",
            label: "项目成员",
            children: membersLoading ? (
              <Spin style={{ display: "block", margin: "40px auto" }} />
            ) : members.length === 0 ? (
              <Empty description="暂无成员" />
            ) : (
              <List
                dataSource={members}
                renderItem={(item) => (
                  <List.Item>
                    <List.Item.Meta
                      avatar={<Avatar icon={<UserOutlined />} />}
                      title={
                        <Space>
                          {item.display_name || item.username}
                          <Tag color={item.role === "owner" ? "gold" : "default"}>
                            {item.role === "owner" ? "组长" : "成员"}
                          </Tag>
                        </Space>
                      }
                      description={item.username}
                    />
                  </List.Item>
                )}
              />
            ),
          },
          {
            key: "timeline",
            label: "时间线",
            children: timelineLoading ? (
              <Spin style={{ display: "block", margin: "40px auto" }} />
            ) : timeline.length === 0 ? (
              <Empty description="暂无变更记录" />
            ) : (
              <Timeline
                items={timeline.map((e) => ({
                  children: (
                    <div>
                      <div style={{ fontWeight: 500 }}>{e.action}</div>
                      {e.detail && (
                        <div style={{ color: "#666", fontSize: 13 }}>
                          {e.detail.current && e.detail.target
                            ? `${STAGE_LABELS[e.detail.current] || e.detail.current} → ${STAGE_LABELS[e.detail.target] || e.detail.target}`
                            : JSON.stringify(e.detail)}
                        </div>
                      )}
                      <div style={{ color: "#999", fontSize: 12 }}>
                        {e.created_at ? new Date(e.created_at).toLocaleString("zh-CN") : ""}
                      </div>
                    </div>
                  ),
                }))}
              />
            ),
          },
        ]} />
      </Card>
    </div>
  );
}
