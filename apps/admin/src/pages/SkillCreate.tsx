import React, { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  Button, Card, Col, Collapse, Form, Input, InputNumber, Popconfirm, Row, Select, Space,
  Tag, Tabs, Upload, message,
} from "antd";
import {
  ArrowLeftOutlined, CodeOutlined, DeleteOutlined, FileTextOutlined,
  HolderOutlined, PaperClipOutlined, PlusOutlined, ReloadOutlined,
  UploadOutlined,
} from "@ant-design/icons";
import type { AxiosError } from "axios";
import type {
  SkillCategoryItem, SkillDetailRecord, SkillFileRecord, ApiErrorResponse,
  WorkflowTimelineStep,
} from "../types";
import {
  createSkill,
  updateSkill,
  getSkill,
  getCategories,
  submitSkill,
  previewSkillMd,
  uploadSkillFile,
  deleteSkillFile,
  regenerateTimeline,
} from "../services/skills";

const { TextArea } = Input;

/**
 * 技能创建/编辑页面
 *
 * 路由:
 * - /skills/create        → 创建新技能
 * - /skills/:id/edit      → 编辑已有技能（从详情页跳转）
 */
export default function SkillCreate() {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const isEdit: boolean = !!id;

  const [form] = Form.useForm();
  const [categories, setCategories] = useState<SkillCategoryItem[]>([]);
  const [preview, setPreview] = useState<string>("");
  const [activeTab, setActiveTab] = useState<string>("edit");
  const [submitting, setSubmitting] = useState(false);

  /* ── 工作流时间线状态 ── */
  type StepWithKey = WorkflowTimelineStep & { _key: string };
  const [timelineSteps, setTimelineSteps] = useState<StepWithKey[]>([]);
  const [regenerating, setRegenerating] = useState(false);
  const dragIndexRef = useRef<number | null>(null);

  /** 为时间线步骤添加稳定的客户端 key（保留已有 key） */
  const withKeys = (steps: WorkflowTimelineStep[]): StepWithKey[] =>
    steps.map((s, i) => ({
      ...s,
      _key: (s as StepWithKey)._key || `step-${i}-${s.title}`,
    }));

  /* ── 附件管理状态（仅编辑模式可用） ── */
  const [files, setFiles] = useState<SkillFileRecord[]>([]);
  const [uploadFileType, setUploadFileType] = useState<string>("reference");
  const [uploadFilePath, setUploadFilePath] = useState<string>("");

  /** 加载分类列表 */
  useEffect(() => {
    getCategories().then((res) => setCategories(res.data.categories)).catch(() => message.error("加载分类列表失败"));
  }, []);

  /** 编辑模式：加载已有技能数据 + 附件列表 */
  const loadSkill = () => {
    if (!id) return;
    getSkill(id).then((res) => {
      const s: SkillDetailRecord = res.data;
      form.setFieldsValue({
        name: s.name,
        slug: s.slug,
        description: s.description,
        content: s.content,
        category: s.category,
        tags: s.tags,
        version: s.version,
        license: s.license,
        compatibility: s.compatibility,
        allowed_tools: s.allowed_tools,
        sort_order: s.sort_order,
      });
      setFiles(s.files || []);
      setTimelineSteps(withKeys(s.workflow_timeline || []));
    }).catch(() => message.error("加载技能数据失败"));
  };
  useEffect(loadSkill, [id, form]);

  /** 保存草稿 */
  const handleSave = async () => {
    try {
      const values = await form.validateFields();
      setSubmitting(true);
      if (isEdit) {
        await updateSkill(id!, {
          ...values,
          workflow_timeline: timelineSteps.map(({ step, title }) => ({ step, title })),
        });
        message.success("已保存");
        loadSkill();
      } else {
        const res = await createSkill(values);
        message.success("技能已创建，可继续上传附件");
        navigate(`/skills/${res.data.id}/edit`, { replace: true });
      }
    } catch (err) {
      if (err && typeof err === "object" && "response" in err) {
        message.error(
          (err as AxiosError<ApiErrorResponse>).response?.data?.message || "保存失败",
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  /** 保存并提交审核 */
  const handleSaveAndSubmit = async () => {
    try {
      const values = await form.validateFields();
      setSubmitting(true);

      let skillId: string = id || "";
      if (isEdit) {
        await updateSkill(id!, {
          ...values,
          workflow_timeline: timelineSteps.map(({ step, title }) => ({ step, title })),
        });
      } else {
        const res = await createSkill(values);
        skillId = res.data.id;
      }

      await submitSkill(skillId);
      message.success("已保存并提交审核");
      navigate(`/skills/${skillId}`);
    } catch (err) {
      if (err && typeof err === "object" && "response" in err) {
        message.error(
          (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  /** 预览 SKILL.md */
  const handlePreview = async () => {
    if (id) {
      const res = await previewSkillMd(id);
      setPreview(res.data.markdown);
    } else {
      const v = form.getFieldsValue();
      const lines: string[] = ["---"];
      lines.push(`name: ${v.slug || ""}`);
      lines.push(`description: ${v.description || ""}`);
      if (v.license) lines.push(`license: ${v.license}`);
      if (v.compatibility) lines.push(`compatibility: ${v.compatibility}`);
      if (v.allowed_tools) lines.push(`allowed-tools: ${v.allowed_tools}`);
      if (v.category || v.tags?.length || v.version) {
        lines.push("metadata:");
        if (v.category) lines.push(`  category: ${v.category}`);
        if (v.tags?.length) lines.push(`  tags: ${v.tags.join(",")}`);
        if (v.version && v.version !== "0.1.0") lines.push(`  version: "${v.version}"`);
      }
      lines.push("---");
      lines.push("");
      lines.push(v.content || "");
      setPreview(lines.join("\n"));
    }
    setActiveTab("preview");
  };

  /* ── 时间线操作 ── */

  /** 添加步骤 */
  const handleAddStep = () => {
    setTimelineSteps((prev) => [
      ...prev,
      { step: prev.length + 1, title: "", _key: crypto.randomUUID() },
    ]);
  };

  /** 修改步骤标题 */
  const handleStepChange = (index: number, title: string) => {
    setTimelineSteps((prev) =>
      prev.map((item, i) => (i === index ? { ...item, title } : item))
    );
  };

  /** 删除步骤 */
  const handleRemoveStep = (index: number) => {
    setTimelineSteps((prev) =>
      prev.filter((_, i) => i !== index).map((item, i) => ({ ...item, step: i + 1 }))
    );
  };

  /** 拖拽排序（使用 ref 避免 dragover 高频事件中的 stale state） */
  const handleDragStart = (index: number) => { dragIndexRef.current = index; };
  const handleDragOver = (e: React.DragEvent, index: number) => {
    e.preventDefault();
    const di = dragIndexRef.current;
    if (di === null || di === index) return;
    dragIndexRef.current = index;
    setTimelineSteps((prev) => {
      const next = [...prev];
      const [moved] = next.splice(di, 1);
      next.splice(index, 0, moved);
      return next.map((item, i) => ({ ...item, step: i + 1 }));
    });
  };
  const handleDragEnd = () => { dragIndexRef.current = null; };

  /** 从内容重新生成时间线 */
  const handleRegenerateTimeline = async () => {
    if (!id) {
      message.warning("请先保存技能后再生成时间线");
      return;
    }
    setRegenerating(true);
    try {
      const res = await regenerateTimeline(id);
      setTimelineSteps(withKeys(res.data.workflow_timeline || []));
      message.success("时间线已重新生成");
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "生成失败",
      );
    } finally {
      setRegenerating(false);
    }
  };

  /* ── 附件操作 ── */

  /** 上传附件 */
  const handleUploadFile = async (file: File) => {
    if (!id) {
      message.warning("请先保存技能后再上传附件");
      return;
    }
    const path: string = uploadFilePath || `${uploadFileType}s/${file.name}`;
    try {
      await uploadSkillFile(id, uploadFileType, path, file);
      message.success("附件已上传");
      setUploadFilePath("");
      loadSkill();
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
      loadSkill();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "删除失败",
      );
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/skills")}>
          返回
        </Button>
        <h2 style={{ margin: 0 }}>{isEdit ? "编辑技能" : "创建技能"}</h2>
      </Space>

      <Form form={form} layout="vertical" initialValues={{ version: "0.1.0" }}>
        {/* ── 基本信息 ── */}
        <Card title="基本信息" style={{ marginBottom: 16 }}>
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item
                name="name"
                label="技能名称（展示用）"
                rules={[{ required: true, message: "请输入技能名称" }]}
              >
                <Input placeholder="如：数据分析助手" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item
                name="slug"
                label="技能标识（slug）"
                rules={[
                  { required: true, message: "请输入技能标识" },
                  {
                    pattern: /^[a-z0-9]([a-z0-9-]*[a-z0-9])?$/,
                    message: "仅允许小写字母、数字、连字符",
                  },
                ]}
                extra="对应 SKILL.md 的 name 字段和目录名"
              >
                <Input placeholder="如：data-analysis" disabled={isEdit} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="version" label="版本号">
                <Input placeholder="0.1.0" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item name="category" label="分类">
                <Select
                  placeholder="选择分类"
                  allowClear
                  options={categories.map((c) => ({ label: c.label, value: c.code }))}
                />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="license" label="许可证">
                <Input placeholder="如：Apache-2.0" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="tags" label="标签">
                <Select mode="tags" placeholder="输入标签后回车" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item
                name="sort_order"
                label="排序"
                extra="留空按分类规则自动生成，越小越靠前"
              >
                <InputNumber
                  style={{ width: "100%" }}
                  min={0}
                  placeholder="留空自动生成"
                />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item
            name="description"
            label="技能描述"
            extra="对应 frontmatter.description，描述用途和触发条件，建议用「当用户需要...时使用」句式"
          >
            <TextArea
              rows={2}
              placeholder="帮助用户进行数据清洗和统计分析。当用户需要分析 CSV/Excel 数据时使用此技能。"
            />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="compatibility" label="环境要求">
                <Input placeholder="如：需要 Python 3.11+ 和 pandas" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="allowed_tools" label="预授权工具（空格分隔）">
                <Input placeholder="如：Bash(python:*) Read Write" />
              </Form.Item>
            </Col>
          </Row>
        </Card>

        {/* ── 技能内容 + 预览 ── */}
        <Card
          title="技能内容（SKILL.md body）"
          style={{ marginBottom: 16 }}
          extra={
            <Tabs
              activeKey={activeTab}
              onChange={(k) => {
                if (k === "preview") handlePreview();
                else setActiveTab(k);
              }}
              items={[
                { key: "edit", label: "编辑" },
                { key: "preview", label: "预览 SKILL.md" },
              ]}
              size="small"
            />
          }
        >
          {activeTab === "edit" ? (
            <Form.Item name="content" noStyle>
              <TextArea
                rows={18}
                placeholder={[
                  "# 数据分析技能",
                  "",
                  "当用户要求分析数据时，按以下步骤执行：",
                  "",
                  "## 步骤",
                  "1. 读取用户提供的数据文件",
                  "2. 识别数据格式和字段类型",
                  "3. 输出统计摘要和趋势图表",
                ].join("\n")}
                style={{ fontFamily: "monospace", fontSize: 13 }}
              />
            </Form.Item>
          ) : (
            <pre
              style={{
                background: "#f5f5f5",
                padding: 16,
                borderRadius: 4,
                maxHeight: 500,
                overflow: "auto",
                whiteSpace: "pre-wrap",
                fontFamily: "monospace",
                fontSize: 13,
              }}
            >
              {preview || "（无内容）"}
            </pre>
          )}
        </Card>

        {/* ── 工作流时间线编辑 ── */}
        <Card
          title={`工作流程时间线 (${timelineSteps.length})`}
          style={{ marginBottom: 16 }}
          extra={
            <Space>
              <Button
                size="small"
                icon={<PlusOutlined />}
                onClick={handleAddStep}
              >
                添加步骤
              </Button>
              {isEdit && (
                <Button
                  size="small"
                  icon={<ReloadOutlined />}
                  loading={regenerating}
                  onClick={handleRegenerateTimeline}
                >
                  从内容重新生成
                </Button>
              )}
            </Space>
          }
        >
          {timelineSteps.length === 0 ? (
            <div style={{ color: "#999", textAlign: "center", padding: 32 }}>
              {isEdit
                ? "暂无时间线，点击「从内容重新生成」或「添加步骤」"
                : "保存技能后可从内容自动生成，或手动添加步骤"}
            </div>
          ) : (
            <div>
              {timelineSteps.map((item, index) => (
                <div
                  key={item._key}
                  draggable
                  onDragStart={() => handleDragStart(index)}
                  onDragOver={(e) => handleDragOver(e, index)}
                  onDragEnd={handleDragEnd}
                  style={{
                    display: "flex",
                    gap: 8,
                    marginBottom: 8,
                    alignItems: "center",
                    padding: "4px 0",
                    borderRadius: 4,
                    cursor: "grab",
                  }}
                >
                  <HolderOutlined style={{ color: "#999", cursor: "grab" }} />
                  <Tag color="blue" style={{ minWidth: 60, textAlign: "center" }}>
                    步骤 {item.step}
                  </Tag>
                  <Input
                    value={item.title}
                    onChange={(e) => handleStepChange(index, e.target.value)}
                    placeholder="步骤描述（不超过 30 字）"
                    maxLength={30}
                    style={{ flex: 1 }}
                  />
                  <Button
                    size="small"
                    danger
                    icon={<DeleteOutlined />}
                    onClick={() => handleRemoveStep(index)}
                  />
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* ── 附件管理（保存后可用） ── */}
        <Card
          title={`附件管理 (${files.length}/20)`}
          style={{ marginBottom: 16 }}
          extra={
            !isEdit && (
              <span style={{ color: "#999", fontSize: 12 }}>
                请先保存技能后再上传附件
              </span>
            )
          }
        >
          {/* 上传区域 */}
          {isEdit && (
            <div
              style={{
                marginBottom: 16,
                display: "flex",
                gap: 8,
                alignItems: "center",
                flexWrap: "wrap",
              }}
            >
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
          {files.length === 0 ? (
            <div style={{ color: "#999", textAlign: "center", padding: 32 }}>
              {isEdit ? "暂无附件，点击上方上传" : "保存技能后可上传附件"}
            </div>
          ) : (
            <Collapse
              accordion
              items={files.map((f) => {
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
                        <span style={{ color: "#999", fontSize: 12 }}>{(f.size / 1024).toFixed(1)}KB</span>
                      </Space>
                      {isEdit && (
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

        {/* ── 操作按钮 ── */}
        <Space>
          <Button onClick={() => navigate("/skills")}>取消</Button>
          <Button type="default" loading={submitting} onClick={handleSave}>
            保存草稿
          </Button>
          <Button type="primary" loading={submitting} onClick={handleSaveAndSubmit}>
            保存并提交审核
          </Button>
        </Space>
      </Form>
    </div>
  );
}
