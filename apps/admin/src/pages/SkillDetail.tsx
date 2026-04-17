import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  Button, Card, Collapse, Descriptions, Empty, Form, Input, InputNumber, List, Modal, Popconfirm, Space,
  Tabs, Tag, Timeline, Upload, Select, Table, message,
} from "antd";
import {
  ArrowLeftOutlined, CodeOutlined, DeleteOutlined, DownloadOutlined,
  EditOutlined, FileTextOutlined, PaperClipOutlined, ReloadOutlined,
  UploadOutlined,
} from "@ant-design/icons";
import type { AxiosError } from "axios";
import type { SkillDetailRecord, SkillCategoryItem, ApiErrorResponse } from "../types";
import type { SkillVersionRecord, SkillVersionDetailRecord } from "../types/skill";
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
  uploadNewVersion,
  approveVersion,
  restoreVersion,
  rejectVersion,
  withdrawVersion,
  listSkillVersions,
  getSkillVersion,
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
const VERSION_STATUS_COLORS: Record<string, string> = {
  pending: "orange",
  archived: "blue",
  rejected: "red",
};
const VERSION_STATUS_LABELS: Record<string, string> = {
  pending: "待审核",
  archived: "历史版本",
  rejected: "已驳回",
};

export default function SkillDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { hasPermission } = useAuth();
  const [activeTab, setActiveTab] = useState(searchParams.get("tab") || "content");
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
  const [versions, setVersions] = useState<SkillVersionRecord[]>([]);
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [versionsFetched, setVersionsFetched] = useState(false);
  const [versionDetail, setVersionDetail] = useState<SkillVersionDetailRecord | null>(null);
  const [versionDetailOpen, setVersionDetailOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [reviewComment, setReviewComment] = useState("");
  const [downloading, setDownloading] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const [republishing, setRepublishing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [reviewing, setReviewing] = useState(false);

  /** 加载技能详情 */
  const fetchSkill = () => {
    if (!id) return;
    setLoading(true);
    getSkill(id)
      .then((res) => setSkill(res.data))
      .catch(() => message.error("加载技能详情失败"))
      .finally(() => setLoading(false));
  };
  useEffect(fetchSkill, [id]);

  /** 加载分类列表 */
  useEffect(() => {
    getCategories().then((res) => setCategories(res.data.categories)).catch(() => message.error("加载分类列表失败"));
  }, []);

  /** 处理 URL 参数：?tab=versions&versionId=xxx → 自动打开版本详情弹窗 */
  useEffect(() => {
    const urlTab = searchParams.get("tab");
    const urlVersionId = searchParams.get("versionId");
    if (urlTab === "versions" && id) {
      setActiveTab("versions");
      // 加载版本列表
      listSkillVersions(id).then((res) => {
        setVersions(res.data.items);
        setVersionsFetched(true);
        // 如果指定了 versionId，自动打开详情弹窗
        if (urlVersionId) {
          getSkillVersion(id, urlVersionId).then((vRes) => {
            setVersionDetail(vRes.data);
            setVersionDetailOpen(true);
          }).catch(() => message.error("加载版本详情失败"));
        }
      }).catch(() => message.error("加载版本列表失败"));
      // 清除 URL 参数，避免刷新重复触发
      setSearchParams({}, { replace: true });
    }
  }, [id]);

  /** 审核操作 */
  const handleReview = async (approved: boolean) => {
    if (!id) return;
    setReviewing(true);
    try {
      await reviewSkill(id, { approved, comment });
      message.success(approved ? "审核通过，已发布" : "已拒绝，退回草稿");
      setComment("");
      fetchSkill();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    } finally {
      setReviewing(false);
    }
  };

  /** 提交审核 */
  const handleSubmit = async () => {
    if (!id) return;
    setSubmitting(true);
    try {
      await submitSkill(id);
      message.success("已提交审核");
      fetchSkill();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "提交失败",
      );
    } finally {
      setSubmitting(false);
    }
  };

  /** 下载 zip */
  const handleDownload = async () => {
    if (!id || !skill) return;
    setDownloading(true);
    try {
      const res = await downloadSkill(id);
      const url: string = URL.createObjectURL(res.data);
      const a: HTMLAnchorElement = document.createElement("a");
      a.href = url;
      a.download = `${skill.slug}.zip`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "下载失败");
    } finally {
      setDownloading(false);
    }
  };

  /** 删除技能 */
  const handleDelete = async () => {
    if (!id) return;
    setDeleting(true);
    try {
      await deleteSkill(id);
      message.success("已删除");
      navigate("/skills");
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败",
      );
    } finally {
      setDeleting(false);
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
    try {
      const res = await previewSkillMd(id);
      setPreviewMd(res.data.markdown);
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "加载预览失败");
    }
  };

  /** 加载版本历史（强制刷新） */
  const fetchVersions = async () => {
    if (!id) return;
    setVersionsLoading(true);
    try {
      const res = await listSkillVersions(id);
      setVersions(res.data.items);
      setVersionsFetched(true);
    } finally {
      setVersionsLoading(false);
    }
  };

  /** 查看版本详情 */
  const handleViewVersion = async (versionId: string) => {
    if (!id) return;
    try {
      const res = await getSkillVersion(id, versionId);
      setVersionDetail(res.data);
      setVersionDetailOpen(true);
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "加载失败",
      );
    }
  };

  /** 上传新版本 */
  const handleUploadNewVersion = async (file: File) => {
    if (!id) return;
    setUploading(true);
    try {
      await uploadNewVersion(id, file);
      message.success("新版本已提交，等待管理员审核");
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "上传失败",
      );
    } finally {
      setUploading(false);
    }
  };

  /** 审核通过版本 */
  const handleApproveVersion = async (versionId: string) => {
    if (!id) return;
    try {
      await approveVersion(id, versionId, reviewComment);
      message.success("版本审核通过，已发布新版本");
      setReviewComment("");
      setVersionDetailOpen(false);
      fetchSkill();
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    }
  };

  /** 驳回版本 */
  const handleRejectVersion = async (versionId: string) => {
    if (!id) return;
    try {
      await rejectVersion(id, versionId, reviewComment);
      message.success("版本已驳回");
      setReviewComment("");
      setVersionDetailOpen(false);
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    }
  };

  /** 撤回版本 */
  const handleWithdrawVersion = async (versionId: string) => {
    if (!id) return;
    try {
      await withdrawVersion(id, versionId);
      message.success("已撤回");
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "撤回失败",
      );
    }
  };

  /** 切换到指定历史版本 */
  const handleRestoreVersion = async (versionId: string) => {
    if (!id) return;
    try {
      await restoreVersion(id, versionId);
      message.success("已切换到该版本");
      fetchSkill();
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "切换失败",
      );
    }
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
    try {
      await deleteSkillFile(id, fileId);
      message.success("附件已删除");
      fetchSkill();
    } catch (err) {
      message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败");
    }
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
      sort_order: skill.sort_order,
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
            <Popconfirm title="确认提交审核？" okText="确认" cancelText="取消" onConfirm={handleSubmit}>
              <Button type="primary" loading={submitting}>提交审核</Button>
            </Popconfirm>
          )}
          <Button icon={<DownloadOutlined />} loading={downloading} onClick={handleDownload}>
            下载 .zip
          </Button>
          {canEdit && skill.status === "published" && (
            <Upload
              showUploadList={false}
              accept=".zip,.rar"
              beforeUpload={(file) => {
                Modal.confirm({
                  title: "提交新版本",
                  content: "上传的新版本将进入审核流程，审核通过后才会替换当前版本。请确保版本号大于当前版本。",
                  onOk: () => handleUploadNewVersion(file),
                });
                return false;
              }}
            >
              <Button icon={<UploadOutlined />} loading={uploading}>
                上传新版本
              </Button>
            </Upload>
          )}
          {skill.status === "published" && hasPermission("skill:archive") && (
            <Popconfirm title="确认下架？" okText="确认" cancelText="取消" onConfirm={async () => { setArchiving(true); try { await archiveSkill(id!); fetchSkill(); } catch (err) { message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "下架失败"); } finally { setArchiving(false); } }}>
              <Button danger loading={archiving}>下架</Button>
            </Popconfirm>
          )}
          {skill.status === "archived" && hasPermission("skill:publish") && (
            <Button loading={republishing} onClick={async () => { setRepublishing(true); try { await publishSkill(id!); fetchSkill(); } catch (err) { message.error((err as AxiosError<ApiErrorResponse>).response?.data?.message || "上架失败"); } finally { setRepublishing(false); } }}>重新上架</Button>
          )}
          {canDelete && (
            <Popconfirm title="确认删除？不可恢复" okText="确认" cancelText="取消" onConfirm={handleDelete}>
              <Button danger loading={deleting} icon={<DeleteOutlined />}>
                删除
              </Button>
            </Popconfirm>
          )}
        </Space>
      </div>

      {/* 主内容区 Tabs */}
      <Tabs
        activeKey={activeTab}
        onChange={(k) => {
          setActiveTab(k);
          if (k === "preview") handleLoadPreview();
          if (k === "versions" && !versionsFetched) fetchVersions();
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
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 4, rowGap: 6 }}>
                      {skill.tags?.length
                        ? skill.tags.map((t) => <Tag key={t} style={{ marginInlineEnd: 0 }}>{t}</Tag>)
                        : "—"}
                    </div>
                  </Descriptions.Item>
                  <Descriptions.Item label="下载量">{skill.downloads}</Descriptions.Item>
                  <Descriptions.Item label="排序">{skill.sort_order}</Descriptions.Item>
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
                    background: "#eaf0fb",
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
                                okText="确认"
                                cancelText="取消"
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
                      <Button danger loading={reviewing} onClick={() => handleReview(false)}>
                        拒绝（退回草稿）
                      </Button>
                      <Button type="primary" loading={reviewing} onClick={() => handleReview(true)}>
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
          {
            key: "versions",
            label: "版本历史",
            children: (
              <Card>
                <Table
                  loading={versionsLoading}
                  dataSource={versions}
                  rowKey="id"
                  pagination={false}
                  locale={{ emptyText: "暂无版本记录" }}
                  columns={[
                    {
                      title: "版本号",
                      dataIndex: "version",
                      width: 160,
                      render: (v: string, record: SkillVersionRecord) => (
                        <Space size={4}>
                          <Tag>v{v}</Tag>
                          {record.is_current && <Tag color="green">当前</Tag>}
                        </Space>
                      ),
                    },
                    {
                      title: "状态",
                      dataIndex: "status",
                      width: 100,
                      render: (s: string) => (
                        <Tag color={VERSION_STATUS_COLORS[s]}>
                          {VERSION_STATUS_LABELS[s] || s}
                        </Tag>
                      ),
                    },
                    {
                      title: "描述",
                      dataIndex: "description",
                      ellipsis: true,
                    },
                    {
                      title: "附件数",
                      dataIndex: "file_count",
                      width: 80,
                    },
                    {
                      title: "时间",
                      dataIndex: "created_at",
                      width: 200,
                      render: (t: string) => t || "—",
                    },
                    {
                      title: "操作",
                      width: 180,
                      render: (_: unknown, record: SkillVersionRecord) => (
                        <Space>
                          <Button
                            type="link"
                            size="small"
                            onClick={() => handleViewVersion(record.id)}
                          >
                            查看
                          </Button>
                          {record.status === "pending" && canEdit && (
                            <Popconfirm title="确认撤回？" okText="确认" cancelText="取消" onConfirm={() => handleWithdrawVersion(record.id)}>
                              <Button type="link" size="small" danger>
                                撤回
                              </Button>
                            </Popconfirm>
                          )}
                          {record.status === "archived"
                            && !record.is_current
                            && hasPermission("skill:review") && (
                            <Popconfirm
                              title="确认切换到此版本？"
                              description="当前版本会保留在历史记录中。"
                              okText="确认切换"
                              cancelText="取消"
                              onConfirm={() => handleRestoreVersion(record.id)}
                            >
                              <Button type="link" size="small">
                                切换到此版本
                              </Button>
                            </Popconfirm>
                          )}
                        </Space>
                      ),
                    },
                  ]}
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
        okText="保存"
        cancelText="取消"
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
          <Form.Item name="sort_order" label="排序" extra="数值越小越靠前">
            <InputNumber style={{ width: "100%" }} min={0} />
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

      {/* 版本详情弹窗 */}
      <Modal
        title={versionDetail ? `版本 v${versionDetail.version}` : "版本详情"}
        open={versionDetailOpen}
        onCancel={() => { setVersionDetailOpen(false); setReviewComment(""); }}
        footer={null}
        width={800}
      >
        {versionDetail && (
          <>
            {/* 审核面板 — 仅 PENDING + 管理员可见 */}
            {versionDetail.status === "pending" && hasPermission("skill:review") && (
              <Card
                title="版本审核"
                type="inner"
                style={{ marginBottom: 16, borderColor: "#faad14" }}
              >
                <Input.TextArea
                  rows={3}
                  placeholder="审核意见（可选）"
                  value={reviewComment}
                  onChange={(e) => setReviewComment(e.target.value)}
                  style={{ marginBottom: 12 }}
                />
                <Space>
                  <Button danger onClick={() => handleRejectVersion(versionDetail.id)}>
                    驳回
                  </Button>
                  <Button type="primary" onClick={() => handleApproveVersion(versionDetail.id)}>
                    通过并发布
                  </Button>
                </Space>
              </Card>
            )}

            {/* 驳回信息 */}
            {versionDetail.status === "rejected" && versionDetail.review_comment && (
              <Card type="inner" style={{ marginBottom: 16, borderColor: "#ff4d4f" }}>
                <div style={{ color: "#ff4d4f", fontWeight: 500 }}>驳回原因：{versionDetail.review_comment}</div>
                <div style={{ color: "#999", fontSize: 12, marginTop: 4 }}>
                  审核时间：{versionDetail.reviewed_at || "—"}
                </div>
              </Card>
            )}

            <Tabs
              items={[
                {
                  key: "info",
                  label: "基本信息",
                  children: (
                    <Descriptions column={2} size="small">
                      <Descriptions.Item label="版本">{versionDetail.version}</Descriptions.Item>
                      <Descriptions.Item label="状态">
                        <Tag color={VERSION_STATUS_COLORS[versionDetail.status]}>
                          {VERSION_STATUS_LABELS[versionDetail.status] || versionDetail.status}
                        </Tag>
                      </Descriptions.Item>
                      <Descriptions.Item label="描述" span={2}>{versionDetail.description || "—"}</Descriptions.Item>
                      <Descriptions.Item label="分类">{versionDetail.category || "—"}</Descriptions.Item>
                      <Descriptions.Item label="许可证">{versionDetail.license || "—"}</Descriptions.Item>
                      <Descriptions.Item label="环境要求">{versionDetail.compatibility || "—"}</Descriptions.Item>
                      <Descriptions.Item label="提交时间">{versionDetail.created_at || "—"}</Descriptions.Item>
                    </Descriptions>
                  ),
                },
                {
                  key: "content",
                  label: "技能内容",
                  children: (
                    <pre
                      style={{
                        background: "#f5f5f5", padding: 16, borderRadius: 4,
                        maxHeight: 500, overflow: "auto", whiteSpace: "pre-wrap",
                        fontFamily: "monospace", fontSize: 13,
                      }}
                    >
                      {versionDetail.content || "（无内容）"}
                    </pre>
                  ),
                },
                {
                  key: "files",
                  label: `附件 (${versionDetail.files.length})`,
                  children: versionDetail.files.length === 0 ? (
                    <Empty description="该版本无附件" />
                  ) : (
                    <Collapse
                      accordion
                      items={versionDetail.files.map((f) => ({
                        key: f.id,
                        label: (
                          <Space>
                            <span>{f.file_path}</span>
                            <Tag>{f.file_type}</Tag>
                            <span style={{ color: "#999", fontSize: 12 }}>{(f.size / 1024).toFixed(1)}KB</span>
                          </Space>
                        ),
                        children: f.content ? (
                          <pre style={{
                            background: "#f5f5f5", padding: 12, borderRadius: 4,
                            maxHeight: 400, overflow: "auto", whiteSpace: "pre-wrap",
                            fontFamily: "monospace", fontSize: 13, margin: 0,
                          }}>
                            {f.content}
                          </pre>
                        ) : (
                          <div style={{ color: "#999" }}>（二进制文件，无法预览）</div>
                        ),
                      }))}
                    />
                  ),
                },
              ]}
            />
          </>
        )}
      </Modal>
    </div>
  );
}
