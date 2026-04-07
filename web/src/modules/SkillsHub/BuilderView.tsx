import { useState, useRef } from 'react';
import { Terminal, Loader2, CheckCircle2, ArrowLeft, Eye, Save, FileCode2, HelpCircle, Upload, UploadCloud } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../../components/ui/dialog';
import { MarkdownContent } from '../../components/MarkdownContent';
import JSZip from 'jszip';
import { createSkillDirect } from '../../lib/api';
import { uploadSkillArchive, submitSkillForReview, type CloudSkillCategory } from '../../lib/cloud-api';
import { useToast } from '../../hooks/useToast';
import { SKILL_GUIDE } from './skill-guide';

const INITIAL_FORM = {
  slug: '', name: '', description: '', content: '',
  version: '0.1.0', license: '', compatibility: '',
  allowed_tools: '', category: '', tags: '',
};

export function BuilderView({ categories }: { categories: CloudSkillCategory[] }) {
  const toast = useToast();
  const [step, setStep] = useState<'edit' | 'preview'>('edit');
  const [installing, setInstalling] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [installed, setInstalled] = useState(false);
  const [uploaded, setUploaded] = useState(false);
  const [form, setForm] = useState(INITIAL_FORM);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [guideOpen, setGuideOpen] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const updateField = (field: keyof typeof form, value: string) => {
    setForm(prev => ({ ...prev, [field]: value }));
    if (errors[field]) {
      setErrors(prev => { const next = { ...prev }; delete next[field]; return next; });
    }
  };

  /** 从表单数据生成完整的 SKILL.md */
  const buildSkillMd = (): string => {
    const desc = form.description.trim();
    const license = form.license.trim();
    const compat = form.compatibility.trim();
    const tools = form.allowed_tools.trim();
    const cat = form.category.trim();
    const tags = form.tags.trim();

    const lines: string[] = ['---'];
    lines.push(`name: ${form.slug}`);
    if (desc) lines.push(`description: ${desc}`);
    if (form.name.trim()) lines.push(`display-name: ${form.name.trim()}`);
    if (license) lines.push(`license: ${license}`);
    if (compat) lines.push(`compatibility: ${compat}`);
    if (tools) lines.push(`allowed-tools: ${tools}`);
    if (cat || tags || (form.version && form.version !== '0.1.0')) {
      lines.push('metadata:');
      if (cat) lines.push(`  category: ${cat}`);
      if (tags) lines.push(`  tags: ${tags}`);
      if (form.version && form.version !== '0.1.0') lines.push(`  version: "${form.version}"`);
    }
    lines.push('---');
    lines.push('');
    lines.push(form.content || '');
    return lines.join('\n');
  };

  const validate = (): boolean => {
    const e: Record<string, string> = {};
    if (!form.slug.trim()) {
      e.slug = '技能标识不能为空';
    } else if (!/^[a-z0-9]([a-z0-9-]*[a-z0-9])?$/.test(form.slug)) {
      e.slug = '仅允许小写字母、数字、连字符，不能以连字符开头或结尾';
    }
    if (!form.description.trim()) {
      e.description = '描述不能为空';
    }
    if (form.version && !/^\d+\.\d+\.\d+$/.test(form.version)) {
      e.version = '版本号格式：x.y.z';
    }
    if (!form.content.trim()) {
      e.content = '技能内容不能为空';
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const handlePreview = () => {
    if (validate()) setStep('preview');
  };

  /** 本地安装 — 直接写入 ~/.claude/skills/{slug}/SKILL.md */
  const handleLocalInstall = async () => {
    setInstalling(true);
    try {
      const md = buildSkillMd();
      const result = await createSkillDirect(form.slug, md);
      if (result.ok) {
        setInstalled(true);
        toast.show(`技能「${form.slug}」本地安装成功`);
      } else {
        toast.show(result.message || '安装失败');
      }
    } catch {
      toast.show('本地安装失败，请重试');
    } finally {
      setInstalling(false);
    }
  };

  /** 上传云端 — 打包为 zip 压缩包并上传，创建草稿后自动提交审核 */
  const handleCloudUpload = async () => {
    setUploading(true);
    try {
      const md = buildSkillMd();
      const zip = new JSZip();
      zip.file('SKILL.md', md);
      const blob = await zip.generateAsync({ type: 'blob' });
      const file = new File([blob], `${form.slug}.zip`, { type: 'application/zip' });
      const skill = await uploadSkillArchive(file);
      // 自动提交审核
      await submitSkillForReview(skill.id);
      setUploaded(true);
      toast.show(`技能「${form.slug}」已上传云端并提交审核`);
    } catch (e) {
      toast.show(e instanceof Error ? e.message : '上传失败，请重试');
    } finally {
      setUploading(false);
    }
  };

  const handleReset = () => {
    setForm(INITIAL_FORM);
    setErrors({});
    setStep('edit');
    setInstalled(false);
    setUploaded(false);
  };

  const handleDirectUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = '';

    if (!file.name.endsWith('.zip')) {
      toast.show('请选择 .zip 格式的压缩包');
      return;
    }

    setUploading(true);
    try {
      const skill = await uploadSkillArchive(file);
      await submitSkillForReview(skill.id);
      toast.show(`技能「${skill.name || skill.slug}」已上传云端并提交审核`);
    } catch (err) {
      toast.show(err instanceof Error ? err.message : '上传失败，请重试');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="h-14 border-b border-zinc-800 bg-zinc-900/30 flex items-center justify-between px-8 shrink-0">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-3">
            <StepIndicator num={1} label="编辑技能" active current={step === 'edit'} />
            <div className={`w-12 h-px ${step === 'preview' ? 'bg-indigo-500' : 'bg-zinc-800'}`} />
            <StepIndicator num={2} label="预览与安装" active={step === 'preview'} current={step === 'preview'} />
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="border-zinc-700 text-zinc-400 hover:text-indigo-400 hover:border-indigo-500/30 hover:bg-indigo-500/5 h-8"
          >
            {uploading ? (
              <><Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" />上传中...</>
            ) : (
              <><UploadCloud className="w-3.5 h-3.5 mr-1.5" />上传压缩包</>
            )}
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".zip"
            className="hidden"
            onChange={handleDirectUpload}
          />
          <Button
            variant="outline"
            size="sm"
            onClick={() => setGuideOpen(true)}
            className="border-zinc-700 text-zinc-400 hover:text-indigo-400 hover:border-indigo-500/30 hover:bg-indigo-500/5 h-8"
          >
            <HelpCircle className="w-3.5 h-3.5 mr-1.5" />
            创建指南
          </Button>
          {step === 'preview' && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setStep('edit')}
              className="border-zinc-700 text-zinc-300 hover:bg-zinc-800 hover:text-white h-8"
            >
              <ArrowLeft className="w-3.5 h-3.5 mr-1.5" />
              返回编辑
            </Button>
          )}
        </div>
      </div>

      {/* 创建指南弹窗 */}
      <SkillGuideDialog open={guideOpen} onClose={() => setGuideOpen(false)} />

      {/* Content */}
      <div className="flex-1 overflow-hidden relative bg-zinc-950">
        {step === 'edit' && (
          <ScrollArea className="h-full">
            <div className="max-w-3xl mx-auto pb-24 p-8 space-y-6">
              {/* 基本信息 */}
              <div>
                <h2 className="text-xl font-bold text-zinc-100 mb-1">创建技能</h2>
                <p className="text-sm text-zinc-500">填写技能信息，生成 SKILL.md 并打包安装到本地。</p>
              </div>

              <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-6 space-y-5">
                <h3 className="text-sm font-semibold text-zinc-300 uppercase tracking-wider">基本信息</h3>

                {/* 技能标识 + 版本号 */}
                <div className="grid grid-cols-3 gap-4">
                  <div className="col-span-2 space-y-1.5">
                    <label className="text-sm font-medium text-zinc-400">技能标识 (slug) <span className="text-red-400">*</span></label>
                    <Input
                      placeholder="如：data-analysis"
                      className="bg-zinc-950 border-zinc-800 h-9"
                      value={form.slug}
                      onChange={e => updateField('slug', e.target.value)}
                    />
                    {errors.slug ? (
                      <p className="text-xs text-red-400">{errors.slug}</p>
                    ) : (
                      <p className="text-xs text-zinc-600">对应 SKILL.md 的 name 字段和目录名，仅小写字母、数字、连字符</p>
                    )}
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-zinc-400">版本号</label>
                    <Input
                      placeholder="0.1.0"
                      className="bg-zinc-950 border-zinc-800 h-9"
                      value={form.version}
                      onChange={e => updateField('version', e.target.value)}
                    />
                    {errors.version && <p className="text-xs text-red-400">{errors.version}</p>}
                  </div>
                </div>

                {/* 展示名称 */}
                <div className="space-y-1.5">
                  <label className="text-sm font-medium text-zinc-400">展示名称</label>
                  <Input
                    placeholder="如：数据分析助手（可选，方便辨识）"
                    className="bg-zinc-950 border-zinc-800 h-9"
                    value={form.name}
                    onChange={e => updateField('name', e.target.value)}
                  />
                </div>

                {/* 描述 */}
                <div className="space-y-1.5">
                  <label className="text-sm font-medium text-zinc-400">技能描述 <span className="text-red-400">*</span></label>
                  <textarea
                    className="w-full bg-zinc-950 border border-zinc-800 rounded-lg p-3 text-sm text-zinc-100 min-h-[72px] focus:ring-1 focus:ring-indigo-500 focus:border-indigo-500 outline-none resize-y placeholder:text-zinc-600"
                    placeholder="描述用途和触发条件。建议用「当用户需要...时使用」句式"
                    value={form.description}
                    onChange={e => updateField('description', e.target.value)}
                  />
                  {errors.description && <p className="text-xs text-red-400">{errors.description}</p>}
                </div>

                {/* 许可证 + 环境要求 */}
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-zinc-400">许可证</label>
                    <Input
                      placeholder="如：Apache-2.0"
                      className="bg-zinc-950 border-zinc-800 h-9"
                      value={form.license}
                      onChange={e => updateField('license', e.target.value)}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-zinc-400">环境要求</label>
                    <Input
                      placeholder="如：Python 3.11+ (pandas)"
                      className="bg-zinc-950 border-zinc-800 h-9"
                      value={form.compatibility}
                      onChange={e => updateField('compatibility', e.target.value)}
                    />
                  </div>
                </div>

                {/* 预授权工具 */}
                <div className="space-y-1.5">
                  <label className="text-sm font-medium text-zinc-400">预授权工具</label>
                  <Input
                    placeholder="空格分隔，如：Bash(python:*) Read Write Glob Grep WebSearch"
                    className="bg-zinc-950 border-zinc-800 h-9"
                    value={form.allowed_tools}
                    onChange={e => updateField('allowed_tools', e.target.value)}
                  />
                </div>

                {/* 分类 + 标签 */}
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-zinc-400">分类</label>
                    <select
                      className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 h-9 text-sm text-zinc-100 focus:ring-1 focus:ring-indigo-500 focus:border-indigo-500 outline-none"
                      value={form.category}
                      onChange={e => updateField('category', e.target.value)}
                    >
                      <option value="">请选择分类</option>
                      {categories.map(cat => (
                        <option key={cat.code} value={cat.code}>{cat.label}</option>
                      ))}
                    </select>
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-zinc-400">标签</label>
                    <Input
                      placeholder="逗号分隔，如：数据分析, 报表"
                      className="bg-zinc-950 border-zinc-800 h-9"
                      value={form.tags}
                      onChange={e => updateField('tags', e.target.value)}
                    />
                  </div>
                </div>
              </div>

              {/* 技能内容 */}
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-zinc-300 uppercase tracking-wider">技能内容 (SKILL.md body)</h3>
                  <Badge variant="outline" className="bg-zinc-950 border-zinc-700 text-zinc-500 text-xs">Markdown</Badge>
                </div>
                <textarea
                  className="w-full bg-zinc-950 border border-zinc-800 rounded-lg p-4 text-sm text-zinc-100 min-h-[360px] focus:ring-1 focus:ring-indigo-500 focus:border-indigo-500 outline-none resize-y font-mono leading-relaxed placeholder:text-zinc-600"
                  placeholder={`# 数据分析技能\n\n## 概述\n\n当用户要求分析数据时，按以下步骤执行：\n\n## 工作流\n\n### 步骤 1：数据接收\n读取用户提供的数据文件...\n\n### 步骤 2：数据分析\n识别数据格式和字段类型...\n\n### 步骤 3：输出结果\n生成统计摘要和图表...`}
                  value={form.content}
                  onChange={e => updateField('content', e.target.value)}
                />
                {errors.content && <p className="text-xs text-red-400">{errors.content}</p>}
              </div>
            </div>
          </ScrollArea>
        )}

        {step === 'preview' && (
          <div className="flex h-full">
            {/* SKILL.md 预览 */}
            <ScrollArea className="flex-1">
              <div className="max-w-3xl mx-auto p-8 pb-24">
                <div className="flex items-center gap-3 mb-6">
                  <FileCode2 className="w-5 h-5 text-indigo-400" />
                  <span className="text-sm font-mono text-zinc-400">{form.slug}/SKILL.md</span>
                </div>
                <pre className="bg-zinc-900 border border-zinc-800 rounded-xl p-6 text-sm text-zinc-300 font-mono leading-relaxed whitespace-pre-wrap overflow-auto">
                  {buildSkillMd()}
                </pre>
              </div>
            </ScrollArea>

            {/* 侧栏信息 */}
            <div className="w-80 border-l border-zinc-800 bg-zinc-900/50 flex flex-col shrink-0">
              <ScrollArea className="flex-1">
                <div className="p-6 space-y-6">
                  <div className="flex items-center gap-3">
                    <div className="w-12 h-12 rounded-lg flex items-center justify-center border bg-indigo-500/10 border-indigo-500/20">
                      <Terminal className="w-6 h-6 text-indigo-400" />
                    </div>
                    <div>
                      <h3 className="text-lg font-bold text-zinc-100">{form.name || form.slug}</h3>
                      <p className="text-xs text-zinc-500">{form.slug} v{form.version}</p>
                    </div>
                  </div>

                  <div>
                    <h4 className="text-xs font-medium text-zinc-500 uppercase mb-2">描述</h4>
                    <p className="text-sm text-zinc-400 leading-relaxed">{form.description}</p>
                  </div>

                  {form.allowed_tools.trim() && (
                    <div>
                      <h4 className="text-xs font-medium text-zinc-500 uppercase mb-2">预授权工具</h4>
                      <div className="flex flex-wrap gap-1.5">
                        {form.allowed_tools.split(/\s+/).filter(Boolean).map(t => (
                          <Badge key={t} variant="outline" className="bg-zinc-950 border-zinc-700 text-zinc-400 text-xs font-mono">{t}</Badge>
                        ))}
                      </div>
                    </div>
                  )}

                  {form.tags.trim() && (
                    <div>
                      <h4 className="text-xs font-medium text-zinc-500 uppercase mb-2">标签</h4>
                      <div className="flex flex-wrap gap-1.5">
                        {form.tags.split(/[,，]/).map(t => t.trim()).filter(Boolean).map(t => (
                          <Badge key={t} className="bg-indigo-500/10 text-indigo-400 border-indigo-500/30 text-xs">{t}</Badge>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="grid grid-cols-2 gap-3">
                    {form.license.trim() && (
                      <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                        <div className="text-[10px] text-zinc-600 uppercase mb-0.5">许可证</div>
                        <div className="text-sm text-zinc-300">{form.license}</div>
                      </div>
                    )}
                    {form.category.trim() && (
                      <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                        <div className="text-[10px] text-zinc-600 uppercase mb-0.5">分类</div>
                        <div className="text-sm text-zinc-300">{form.category}</div>
                      </div>
                    )}
                    {form.compatibility.trim() && (
                      <div className="col-span-2 p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                        <div className="text-[10px] text-zinc-600 uppercase mb-0.5">环境要求</div>
                        <div className="text-sm text-zinc-300">{form.compatibility}</div>
                      </div>
                    )}
                  </div>
                </div>
              </ScrollArea>

              {/* 操作按钮 */}
              <div className="p-6 border-t border-zinc-800 bg-zinc-950 shrink-0 space-y-2.5">
                {(installed || uploaded) ? (
                  <>
                    {installed && (
                      <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400">
                        <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> 本地安装成功
                      </div>
                    )}
                    {uploaded && (
                      <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-xs text-indigo-400">
                        <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> 已上传云端，等待审核
                      </div>
                    )}
                    <Button variant="outline" onClick={handleReset} className="w-full border-zinc-700 text-zinc-400 hover:bg-zinc-800 hover:text-white h-9">
                      创建新技能
                    </Button>
                  </>
                ) : (
                  <>
                    {/* 本地安装 */}
                    <Button
                      className="w-full bg-indigo-600 hover:bg-indigo-700 text-white h-10"
                      disabled={installing || uploading}
                      onClick={handleLocalInstall}
                    >
                      {installing ? (
                        <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> 安装中...</>
                      ) : (
                        <><Save className="w-4 h-4 mr-2" /> 本地安装</>
                      )}
                    </Button>
                    {/* 上传云端 */}
                    <Button
                      variant="outline"
                      className="w-full border-zinc-700 text-zinc-400 hover:text-indigo-400 hover:border-indigo-500/30 hover:bg-indigo-500/5 h-9"
                      disabled={installing || uploading}
                      onClick={handleCloudUpload}
                    >
                      {uploading ? (
                        <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> 上传中...</>
                      ) : (
                        <><Upload className="w-4 h-4 mr-2" /> 上传云端</>
                      )}
                    </Button>
                    <p className="text-[10px] text-zinc-600 text-center">云端技能需审核通过后才会在技能商店出现</p>
                  </>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Footer (edit step only) */}
      {step === 'edit' && (
        <div className="h-14 border-t border-zinc-800 bg-zinc-900/50 flex items-center justify-end px-8 shrink-0">
          <Button onClick={handlePreview} className="bg-indigo-600 hover:bg-indigo-700 text-white h-9">
            <Eye className="w-4 h-4 mr-2" />
            预览 SKILL.md
          </Button>
        </div>
      )}
    </div>
  );
}

function StepIndicator({ num, label, active, current }: { num: number; label: string; active: boolean; current: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-colors ${
        active
          ? 'bg-indigo-600 text-white shadow-[0_0_10px_rgba(79,70,229,0.4)]'
          : 'bg-zinc-800 text-zinc-500 border border-zinc-700'
      }`}>
        {num}
      </div>
      <span className={`text-sm font-medium ${current ? 'text-zinc-100' : (active ? 'text-zinc-400' : 'text-zinc-500')}`}>
        {label}
      </span>
    </div>
  );
}

// ── SKILL.md 创建指南弹窗 ──

function SkillGuideDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose(); }}>
      <DialogContent
        className="sm:max-w-3xl glass-dialog p-0"
        style={{ maxHeight: '85vh', display: 'flex', flexDirection: 'column' }}
      >
        <DialogHeader className="px-6 pt-5 pb-3 shrink-0" style={{ borderBottom: '1px solid var(--glass-border, rgba(77,108,248,0.08))' }}>
          <DialogTitle className="flex items-center gap-2 text-lg">
            <HelpCircle className="w-5 h-5 text-indigo-400" />
            SKILL.md 创建指南
          </DialogTitle>
        </DialogHeader>
        <div className="flex-1 overflow-y-auto px-6 py-4 prose-fileview">
          <MarkdownContent content={SKILL_GUIDE} />
        </div>
      </DialogContent>
    </Dialog>
  );
}
