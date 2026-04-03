import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  Button, Card, Collapse, Descriptions, Empty, Form, Input, List, Modal, Popconfirm, Space,
  Tabs, Tag, Timeline, Upload, Select, message,
} from "antd";
import {
  ArrowLeftOutlined, CodeOutlined, DeleteOutlined, DownloadOutlined,
  EditOutlined, FileTextOutlined, PaperClipOutlined, ReloadOutlined,
  UploadOutlined,
} from "@ant-design/icons";
import type { AxiosError } from "axios";
import type { SkillDetailRecord, SkillCategoryItem, ApiErrorResponse } from "../types";
import { useAuth } from "../contexts/AuthContext";
import {
  getSkill,
  getCategories,
  reviewSkill,
  publishSkill,
  archiveSkill,
  deleteSkill,
  downloadSkill,
  submitSkill,
  uploadSkillFile,
  deleteSkillFile,
  previewSkillMd,
  regenerateTimeline,
  updateSkill,
} from "../services/skills";

/** 状态颜色映射 */
const STATUS_COLORS: Record<string, string> = {
  draft: "default",
  submitted: "orange",
  published: "green",
  archived: "red",
};
const STATUS_LABELS: Record<string, string> = {
  draft: "草稿",
  submitted: "待审核",
  published: "已发布",
  archived: "已下架",
};
const REVIEW_STATUS_LABELS: Record<string, string> = {
  approved: "通过",
  rejected: "拒绝",
  pending: "待处理",
};

export default function SkillDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { hasPermission } = useAuth();
  const [skill, setSkill] = useState<SkillDetailRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [comment, setComment] = useState("");
  const [previewMd, setPreviewMd] = useState("");
  const [contentView, setContentView] = useState<"rendered" | "source">("rendered");
  const [uploadFileType, setUploadFileType] = useState("reference");
  const [uploadFilePath, setUploadFilePath] = useState("");
  const [regenerating, setRegenerating] = useState(false);
  const [categories, setCategories] = useState<SkillCategoryItem[]>([]);
  const [editModalOpen, setEditModalOpen] = useState(false);
  const [editForm] = Form.useForm();
  const [editSaving, setEditSaving] = useState(false);

  /** 加载技能详情 */
  const fetchSkill = () => {
    if (!id) return;
    setLoading(true);
    getSkill(id)
      .then((res) => setSkill(res.data))
      .finally(() => setLoading(false));
  };
  useEffect(fetchSkill, [id]);

  /** 加载分类列表 */
  useEffect(() => {
    getCategories().then((res) => setCategories(res.data.categories));
  }, []);

  /** 审核操作 */
  const handleReview = async (approved: boolean) => {
    if (!id) return;
    try {
      await reviewSkill(id, { approved, comment });
      message.success(approved ? "审核通过，已发布" : "已拒绝，退回草稿");
      setComment("");
      fetchSkill();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    }
  };

  /** 提交审核 */
  const handleSubmit = async () => {
    if (!id) return;
    try {
      await submitSkill(id);
      message.success("已提交审核");
      fetchSkill();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "提交失败",
      );
    }
  };

  /** 下载 zip */
  const handleDownload = async () => {
    if (!id || !skill) return;
    const res = await downloadSkill(id);
    const url: string = URL.createObjectURL(res.data);
    const a: HTMLAnchorElement = document.createElement("a");
    a.href = url;
    a.download = `${skill.slug}.zip`;
    a.click();
    URL.revokeObjectURL(url);
  };

  /** 删除技能 */
  const handleDelete = async () => {
    if (!id) return;
    try {
      await deleteSkill(id);
      message.success("已删除");
      navigate("/skills");
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败",
      );
    }
  };

  /** 重新生成时间线 */
  const handleRegenerateTimeline = async () => {
    if (!id) return;
    setRegenerating(true);
    try {
      const res = await regenerateTimeline(id);
      setSkill((prev) => prev ? { ...prev, workflow_timeline: res.data.workflow_timeline } : prev);
      message.success("时间线已重新生成");
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "生成失败",
      );
    } finally {
      setRegenerating(false);
    }
  };

  /** 加载 SKILL.md 预览 */
  const handleLoadPreview = async () => {
    if (!id) return;
    const res = await previewSkillMd(id);
    setPreviewMd(res.data.markdown);
  };

  /** 上传附件 */
  const handleUploadFile = async (file: File) => {
    if (!id) return;
    const path: string = uploadFilePath || `${uploadFileType}s/${file.name}`;
    try {
      await uploadSkillFile(id, uploadFileType, path, file);
      message.success("附件已上传");
      setUploadFilePath("");
      fetchSkill();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "上传失败",
      );
    }
  };

  /** 删除附件 */
  const handleDeleteFile = async (fileId: string) => {
    if (!id) return;
    await deleteSkillFile(id, fileId);
    message.success("附件已删除");
    fetchSkill();
  };

  /** 打开编辑弹窗 */
  const handleOpenEdit = () => {
    if (!skill) return;
    editForm.setFieldsValue({
      name: skill.name,
      description: skill.description,
      category: skill.category,
      version: skill.version,
      tags: skill.tags,
      license: skill.license,
      compatibility: skill.compatibility,
      allowed_tools: skill.allowed_tools,
    });
    setEditModalOpen(true);
  };

  /** 保存基本信息编辑 */
  const handleSaveEdit = async () => {
    if (!id) return;
    try {
      const values = await editForm.validateFields();
      setEditSaving(true);
      await updateSkill(id, values);
      message.success("基本信息已更新");
      setEditModalOpen(false);
      fetchSkill();
    } catch (err) {
      if ((err as AxiosError)?.response) {
        message.error(
          (err as AxiosError<ApiErrorResponse>).response?.data?.message || "保存失败",
        );
      }
    } finally {
      setEditSaving(false);
    }
  };

  if (loading || !skill) {
    return <div>加载中...</div>;
  }

  const canEdit: boolean = hasPermission("skill:write");
  const canReview: boolean = hasPermission("skill:review") && skill.status === "submitted";
  const canDelete: boolean =
    hasPermission("skill:write") && (skill.status === "draft" || skill.status === "archived");

  return (
    <div>
      {/* 顶部导航 */}
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/skills")}>
            返回
          </Button>
          <h2 style={{ margin: 0 }}>{skill.name}</h2>
          <Tag>{skill.slug}</Tag>
          <Tag>v{skill.version}</Tag>
          <Tag color={STATUS_COLORS[skill.status]}>
            {STATUS_LABELS[skill.status] || skill.status}
          </Tag>
        </Space>
        <Space>
          {canEdit && (
            <Button icon={<EditOutlined />} onClick={handleOpenEdit}>
              编辑信息
            </Button>
          )}
          {skill.status === "draft" && canEdit && (
            <Button onClick={() => navigate(`/skills/${id}/edit`)}>
              编辑内容
            </Button>
          )}
          {skill.status === "draft" && hasPermission("skill:submit") && (
            <Popconfirm title="确认提交审核？" onConfirm={handleSubmit}>
              <Button type="primary">提交审核</Button>
            </Popconfirm>
          )}
          <Button icon={<DownloadOutlined />} onClick={handleDownload}>
            下载 .zip
          </Button>
          {skill.status === "published" && hasPermission("skill:archive") && (
            <Popconfirm title="确认下架？" onConfirm={() => archiveSkill(id!).then(fetchSkill)}>
              <Button danger>下架</Button>
            </Popconfirm>
          )}
          {skill.status === "archived" && hasPermission("skill:publish") && (
            <Button onClick={() => publishSkill(id!).then(fetchSkill)}>重新上架</Button>
          )}
          {canDelete && (
            <Popconfirm title="确认删除？不可恢复" onConfirm={handleDelete}>
              <Button danger icon={<DeleteOutlined />}>
                删除
              </Button>
            </Popconfirm>
          )}
        </Space>
      </div>

      {/* 主内容区 Tabs */}
      <Tabs
        defaultActiveKey="content"
        onChange={(k) => {
          if (k === "preview") handleLoadPreview();
        }}
        items={[
          {
            key: "info",
            label: "基本信息",
            children: (
              <Card>
                <Descriptions column={2}>
                  <Descriptions.Item label="技能名称">{skill.name}</Descriptions.Item>
                  <Descriptions.Item label="标识(slug)">{skill.slug}</Descriptions.Item>
                  <Descriptions.Item label="版本">{skill.version}</Descriptions.Item>
                  <Descriptions.Item label="分类">{skill.category ? (categories.find((c) => c.code === skill.category)?.label || skill.category) : "—"}</Descriptions.Item>
                  <Descriptions.Item label="标签">
                    {skill.tags?.map((t) => <Tag key={t}>{t}</Tag>) || "—"}
                  </Descriptions.Item>
                  <Descriptions.Item label="下载量">{skill.downloads}</Descriptions.Item>
                  <Descriptions.Item label="许可证">{skill.license || "—"}</Descriptions.Item>
                  <Descriptions.Item label="环境要求">{skill.compatibility || "—"}</Descriptions.Item>
                  <Descriptions.Item label="预授权工具" span={2}>
                    {skill.allowed_tools || "—"}
                  </Descriptions.Item>
                  <Descriptions.Item label="描述" span={2}>
                    {skill.description || "—"}
                  </Descriptions.Item>
                </Descriptions>
              </Card>
            ),
          },
          {
            key: "workflow",
            label: `工作流程 (${skill.workflow_timeline?.length || 0})`,
            children: (
              <Card
                extra={
                  canEdit && (
                    <Button
                      icon={<ReloadOutlined />}
                      loading={regenerating}
                      onClick={handleRegenerateTimeline}
                    >
                      从内容重新生成
                    </Button>
                  )
                }
              >
                {skill.workflow_timeline?.length > 0 ? (
                  <Timeline
                    items={skill.workflow_timeline.map((item) => ({
                      color: "blue",
                      children: (
                        <span>
                          <Tag color="blue" style={{ marginRight: 8 }}>
                            步骤 {item.step}
                          </Tag>
                          {item.title}
                        </span>
                      ),
                    }))}
                  />
                ) : (
                  <Empty description="暂无工作流程，请点击「从内容重新生成」" />
                )}
              </Card>
            ),
          },
          {
            key: "content",
            label: "技能内容",
            children: (
              <Card
                extra={
                  <Button
                    size="small"
                    onClick={() => setContentView(contentView === "rendered" ? "source" : "rendered")}
                  >
                    {contentView === "rendered" ? "查看源码" : "渲染预览"}
                  </Button>
                }
              >
                <pre
                  style={{
                    background: "#f5f5f5",
                    padding: 16,
                    borderRadius: 4,
                    maxHeight: 600,
                    overflow: "auto",
                    whiteSpace: "pre-wrap",
                    fontFamily: "monospace",
                    fontSize: 13,
                  }}
                >
                  {skill.content || "（无内容）"}
                </pre>
              </Card>
            ),
          },
          {
            key: "preview",
            label: "SKILL.md 预览",
            children: (
              <Card>
                <pre
                  style={{
                    background: "#f0f5ff",
                    padding: 16,
                    borderRadius: 4,
                    maxHeight: 600,
                    overflow: "auto",
                    whiteSpace: "pre-wrap",
                    fontFamily: "monospace",
                    fontSize: 13,
                  }}
                >
                  {previewMd || "加载中..."}
                </pre>
              </Card>
            ),
          },
          {
            key: "files",
            label: `附件 (${skill.files.length})`,
            children: (
              <Card>
                {/* 上传区域（仅草稿状态可编辑） */}
                {canEdit && skill.status === "draft" && (
                  <div style={{ marginBottom: 16, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                    <Select
                      value={uploadFileType}
                      onChange={setUploadFileType}
                      style={{ width: 120 }}
                      options={[
                        { label: "脚本", value: "script" },
                        { label: "参考文档", value: "reference" },
                        { label: "资源", value: "asset" },
                      ]}
                    />
                    <Input
                      placeholder="文件路径(可选)，如 scripts/run.py"
                      value={uploadFilePath}
                      onChange={(e) => setUploadFilePath(e.target.value)}
                      style={{ width: 300 }}
                    />
                    <Upload
                      showUploadList={false}
                      beforeUpload={(file) => {
                        handleUploadFile(file);
                        return false;
                      }}
                    >
                      <Button icon={<UploadOutlined />}>上传文件</Button>
                    </Upload>
                  </div>
                )}

                {/* 附件列表（可展开查看内容） */}
                {skill.files.length === 0 ? (
                  <div style={{ color: "#999", textAlign: "center", padding: 32 }}>暂无附件</div>
                ) : (
                  <Collapse
                    accordion
                    items={skill.files.map((f) => {
                      const icon =
                        f.file_type === "script" ? <CodeOutlined /> :
                        f.file_type === "reference" ? <FileTextOutlined /> :
                        <PaperClipOutlined />;
                      const typeLabel =
                        f.file_type === "script" ? "脚本" :
                        f.file_type === "reference" ? "参考文档" : "资源";

                      return {
                        key: f.id,
                        label: (
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", width: "100%" }}>
                            <Space>
                              {icon}
                              <span style={{ fontWeight: 500 }}>{f.file_path}</span>
                              <Tag>{typeLabel}</Tag>
                              <span style={{ color: "#999", fontSize: 12 }}>
                                {(f.size / 1024).toFixed(1)}KB
                              </span>
                            </Space>
                            {canEdit && skill.status === "draft" && (
                              <Popconfirm
                                title="确认删除此附件？"
                                onConfirm={(e) => {
                                  e?.stopPropagation();
                                  handleDeleteFile(f.id);
                                }}
                              >
                                <Button
                                  size="small"
                                  danger
                                  icon={<DeleteOutlined />}
                                  onClick={(e) => e.stopPropagation()}
                                >
                                  删除
                                </Button>
                              </Popconfirm>
                            )}
                          </div>
                        ),
                        children: f.content ? (
                          <pre
                            style={{
                              background: "#f5f5f5",
                              padding: 12,
                              borderRadius: 4,
                              maxHeight: 400,
                              overflow: "auto",
                              whiteSpace: "pre-wrap",
                              fontFamily: "monospace",
                              fontSize: 13,
                              margin: 0,
                            }}
                          >
                            {f.content}
                          </pre>
                        ) : (
                          <div style={{ color: "#999" }}>（二进制文件，无法预览）</div>
                        ),
                      };
                    })}
                  />
                )}
              </Card>
            ),
          },
          {
            key: "reviews",
            label: `审核历史 (${skill.reviews.length})`,
            children: (
              <Card>
                {/* 审核操作面板（仅 submitted + admin 可见） */}
                {canReview && (
                  <Card
                    title="审核操作"
                    type="inner"
                    style={{ marginBottom: 16, borderColor: "#faad14" }}
                  >
                    <Input.TextArea
                      rows={3}
                      placeholder="审核意见（可选）"
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                      style={{ marginBottom: 12 }}
                    />
                    <Space>
                      <Button danger onClick={() => handleReview(false)}>
                        拒绝（退回草稿）
                      </Button>
                      <Button type="primary" onClick={() => handleReview(true)}>
                        通过并发布
                      </Button>
                    </Space>
                  </Card>
                )}
                <List
                  dataSource={skill.reviews}
                  locale={{ emptyText: "暂无审核记录" }}
                  renderItem={(r) => (
                    <List.Item>
                      <List.Item.Meta
                        title={
                          <Space>
                            <Tag color={r.status === "approved" ? "green" : "red"}>
                              {REVIEW_STATUS_LABELS[r.status] || r.status}
                            </Tag>
                            <span style={{ color: "#999" }}>{r.created_at}</span>
                          </Space>
                        }
                        description={r.comment || "（无审核意见）"}
                      />
                    </List.Item>
                  )}
                />
              </Card>
            ),
          },
        ]}
      />

      {/* 编辑基本信息弹窗 */}
      <Modal
        title="编辑基本信息"
        open={editModalOpen}
        onCancel={() => setEditModalOpen(false)}
        onOk={handleSaveEdit}
        confirmLoading={editSaving}
        width={640}
      >
        <Form form={editForm} layout="vertical">
          <Form.Item name="name" label="技能名称" rules={[{ required: true, message: "请输入技能名称" }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item name="category" label="分类">
            <Select
              placeholder="选择分类"
              allowClear
              options={categories.map((c) => ({ label: c.label, value: c.code }))}
            />
          </Form.Item>
          <Form.Item name="version" label="版本">
            <Input />
          </Form.Item>
          <Form.Item name="tags" label="标签">
            <Select mode="tags" placeholder="输入标签后回车" />
          </Form.Item>
          <Form.Item name="license" label="许可证">
            <Input placeholder="如 Apache-2.0" />
          </Form.Item>
          <Form.Item name="compatibility" label="环境要求">
            <Input />
          </Form.Item>
          <Form.Item name="allowed_tools" label="预授权工具">
            <Input placeholder='如 "Bash(git:*) Read Write"' />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
