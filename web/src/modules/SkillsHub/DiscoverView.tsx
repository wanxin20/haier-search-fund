import { useState, useEffect, useCallback, useDeferredValue, useMemo } from 'react';
import {
  Loader2, CheckCircle2, AlertCircle, Terminal, Check,
  FileText, Shield, Wrench, Tag, Clock, Download, ArrowLeft, ArrowUp,
  Eye, Edit3, DownloadCloud, ChevronDown,
} from 'lucide-react';
import { Button } from '../../components/ui/button';
import { ScrollArea } from '../../components/ui/scroll-area';
import { getCloudSkills, type CloudSkill, type CloudSkillCategory } from '../../lib/cloud-api';
import { formatSize, compareVersion } from '../../lib/utils';
import { getSkillDetail, type SkillDetail, type SkillFile } from '../../lib/services/cloud-skills';
import {
  getSkills, installSkillLocal, getLocalSkillContent, createSkillDirect,
  getLocalSkillFile, saveLocalSkillFile,
} from '../../lib/api';
import { useToast } from '../../hooks/useToast';
import { MarkdownContent } from '../../components/MarkdownContent';

const NO_DESC = '暂无描述';

/* ── 多彩图标色板 ─────────────────────────────────── */

const PALETTE = [
  '#10b981', '#6366f1', '#f59e0b', '#ef4444', '#8b5cf6',
  '#06b6d4', '#f97316', '#ec4899', '#14b8a6', '#0ea5e9',
  '#84cc16', '#d946ef',
];

function strHash(s: string) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = s.charCodeAt(i) + ((h << 5) - h);
  return Math.abs(h);
}

/**
 * 剥离 Markdown 开头的 YAML frontmatter（--- ... --- 块）。
 * 仅用于渲染侧，editBuffer 里仍保留完整内容以便保存。
 */
function stripFrontmatter(md: string): string {
  if (!md || !md.startsWith('---')) return md;
  const m = md.match(/^---\s*\r?\n([\s\S]*?)\r?\n---\s*(\r?\n|$)/);
  return m ? md.slice(m[0].length) : md;
}

/* ── 技能图标（Squircle 风格） ────────────────────── */

function SkillIcon({ name, size = 32 }: { name: string; size?: number }) {
  const bg = PALETTE[strHash(name) % PALETTE.length];
  const ch = (name.replace(/^[@/]/, '')[0] || '?').toUpperCase();
  return (
    <div
      className="rounded-lg shrink-0 flex items-center justify-center text-white font-semibold"
      style={{ width: size, height: size, backgroundColor: bg, fontSize: size * 0.4 }}
    >
      {ch}
    </div>
  );
}

/* ── 紧凑技能卡片 ─────────────────────────────────── */

function SkillCard({
  skill, installed, updatable, installing, onClick, onAction,
}: {
  skill: CloudSkill;
  installed: boolean;
  updatable?: boolean;
  installing?: boolean;
  onClick: () => void;
  onAction?: () => void;
}) {
  return (
    <div
      onClick={onClick}
      className="group relative flex items-start gap-3 p-4 rounded-lg border border-gray-100 bg-white hover:shadow-sm hover:border-gray-200 cursor-pointer transition-all duration-150"
    >
      <SkillIcon name={skill.name} />
      <div className="min-w-0 flex-1">
        <span className="text-sm font-semibold text-gray-900 truncate block">
          {skill.name}
        </span>
        <p className="text-[13px] text-gray-500 line-clamp-2 mt-0.5 leading-relaxed">
          {skill.description || NO_DESC}
        </p>
      </div>
      {/* 已安装标记 — 可更新时显示橙色↑，可点击触发更新；否则绿色✓ */}
      {installed && (
        updatable ? (
          <button
            className="absolute top-2.5 right-2.5 w-5 h-5 rounded-full bg-amber-50 hover:bg-amber-100 flex items-center justify-center text-amber-500"
            onClick={(e) => { e.stopPropagation(); onAction?.(); }}
            disabled={!!installing}
            title={`更新到 v${skill.version}`}
            aria-label="更新"
          >
            {installing ? <Loader2 className="w-3 h-3 animate-spin" /> : <ArrowUp className="w-3 h-3" strokeWidth={3} />}
          </button>
        ) : (
          <span className="absolute top-2.5 right-2.5 w-4 h-4 rounded-full bg-emerald-50 flex items-center justify-center">
            <Check className="w-2.5 h-2.5 text-emerald-500" strokeWidth={3} />
          </span>
        )
      )}
      {/* 安装按钮 — 悬停出现 */}
      {!installed && onAction && (
        <button
          className="absolute top-2.5 right-2.5 opacity-0 group-hover:opacity-100 transition-opacity w-6 h-6 rounded-md bg-indigo-50 hover:bg-indigo-100 flex items-center justify-center text-indigo-500 text-sm leading-none"
          onClick={(e) => { e.stopPropagation(); onAction(); }}
          disabled={!!installing}
          aria-label="安装"
        >
          {installing ? <Loader2 className="w-3 h-3 animate-spin" /> : '+'}
        </button>
      )}
    </div>
  );
}

/* ── 附件文件单项（可展开预览/编辑） ──────────────── */

// null 表示尚未加载；binary 表示不支持文本预览；missing 表示文件不在本地且云端也未存文本；
// error 表示加载失败（需要在面板内给出明确提示而不是留白）；
// text 变体同时承载磁盘内容(saved)和编辑 buffer
type FileContentState =
  | null
  | { kind: 'binary' }
  | { kind: 'missing' }
  | { kind: 'error'; message: string }
  | { kind: 'text'; saved: string; buffer: string; truncated: boolean };

function SkillFileItem({
  file, slug, installed,
}: {
  file: SkillFile;
  slug: string;
  installed: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [content, setContent] = useState<FileContentState>(null);
  const { show: showToast } = useToast();

  const loadContent = useCallback(async () => {
    setLoading(true);
    try {
      if (installed) {
        const r = await getLocalSkillFile(slug, file.file_path);
        if (r.exists && !r.is_text) {
          setContent({ kind: 'binary' });
          return;
        }
        // 本地不存在时回退到云端只读副本；若云端也无文本内容（二进制/未同步），
        // 要给出明确的 missing/binary 提示，避免渲染成空 textarea 让用户误以为"没反应"
        if (!r.exists) {
          if (file.content === null) {
            setContent({ kind: 'binary' });
            return;
          }
          setContent({ kind: 'text', saved: file.content, buffer: file.content, truncated: false });
          return;
        }
        setContent({ kind: 'text', saved: r.content, buffer: r.content, truncated: r.truncated });
      } else if (file.content === null) {
        setContent({ kind: 'binary' });
      } else {
        setContent({ kind: 'text', saved: file.content, buffer: file.content, truncated: false });
      }
    } catch (e) {
      // 不仅 toast，还在面板内显式渲染错误，避免展开后一片空白
      const message = e instanceof Error ? e.message : '读取文件失败';
      setContent({ kind: 'error', message });
      showToast('读取文件失败');
    } finally {
      setLoading(false);
    }
  }, [installed, slug, file.file_path, file.content, showToast]);

  const handleToggle = () => {
    if (!expanded && content === null) {
      void loadContent();
    }
    setExpanded(!expanded);
  };

  const dirty =
    installed && content?.kind === 'text' && content.buffer !== content.saved;

  const handleSave = async () => {
    if (!dirty || content?.kind !== 'text') return;
    setSaving(true);
    try {
      const r = await saveLocalSkillFile(slug, file.file_path, content.buffer);
      if (!r.ok) {
        showToast(r.message || '保存失败');
        return;
      }
      setContent({ ...content, saved: content.buffer });
      showToast(`${file.file_name} 已保存`);
    } catch {
      showToast('保存失败，请重试');
    } finally {
      setSaving(false);
    }
  };

  const handleReset = () => {
    if (content?.kind === 'text') {
      setContent({ ...content, buffer: content.saved });
    }
  };

  const handleBufferChange = (value: string) => {
    if (content?.kind === 'text') {
      setContent({ ...content, buffer: value });
    }
  };

  return (
    <div className="rounded-xl bg-gray-50 border border-gray-100 overflow-hidden">
      <button
        type="button"
        onClick={handleToggle}
        className="w-full flex items-center gap-3 p-4 hover:bg-gray-100 transition-colors text-left"
      >
        <div className="w-10 h-10 rounded-lg bg-white border border-gray-200 flex items-center justify-center shrink-0">
          <FileText className="w-5 h-5 text-gray-400" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-sm font-medium text-gray-700 truncate">
            {file.file_name}
            {dirty && <span className="ml-2 text-amber-500 text-xs">● 未保存</span>}
          </div>
          <div className="text-xs text-gray-400 mt-0.5">
            {file.file_type} &middot; {formatSize(file.size)}
            {file.file_path && <> &middot; {file.file_path}</>}
          </div>
        </div>
        <ChevronDown
          className={`w-4 h-4 text-gray-400 shrink-0 transition-transform ${expanded ? 'rotate-180' : ''}`}
        />
      </button>

      {expanded && (
        <div className="border-t border-gray-200 bg-white">
          {loading ? (
            <div className="p-6 flex items-center justify-center">
              <Loader2 className="w-5 h-5 text-indigo-500 animate-spin" />
            </div>
          ) : content?.kind === 'binary' ? (
            <div className="p-6 text-sm text-gray-400 text-center">
              二进制文件，暂不支持在此预览
            </div>
          ) : content?.kind === 'missing' ? (
            <div className="p-6 text-sm text-gray-400 text-center">
              文件不在本地，云端也未存文本副本 — 可尝试重新安装技能
            </div>
          ) : content?.kind === 'error' ? (
            <div className="p-6 text-sm text-red-500 text-center">
              读取失败：{content.message}
            </div>
          ) : content?.kind === 'text' ? (
            <div className="p-4 space-y-3">
              <div className="flex items-center justify-between gap-3">
                <div className="text-xs text-gray-400 truncate">
                  {installed
                    ? <>本地路径：~/.gos-agent/engine/skills/{slug}/{file.file_path}</>
                    : <>云端内容（未安装，只读）</>}
                  {content.truncated && <span className="ml-2 text-amber-500">· 已截断（&gt;1 MB）</span>}
                </div>
                {installed && (
                  <div className="flex items-center gap-2 shrink-0">
                    <Button
                      variant="outline"
                      className="h-8 px-3 text-xs"
                      onClick={handleReset}
                      disabled={!dirty || saving}
                    >
                      撤销
                    </Button>
                    <Button
                      className="h-8 px-3 text-xs bg-indigo-600 hover:bg-indigo-700 text-white"
                      onClick={handleSave}
                      disabled={!dirty || saving}
                    >
                      {saving
                        ? <><Loader2 className="w-3 h-3 mr-1 animate-spin" /> 保存中</>
                        : '保存'}
                    </Button>
                  </div>
                )}
              </div>
              <textarea
                value={content.buffer}
                onChange={(e) => handleBufferChange(e.target.value)}
                readOnly={!installed}
                spellCheck={false}
                className={`w-full h-[50vh] p-4 rounded-lg border border-gray-200 bg-gray-50 font-mono text-[13px] leading-relaxed text-gray-800 resize-none focus:outline-none ${
                  installed
                    ? 'focus:ring-2 focus:ring-indigo-200 focus:border-indigo-300'
                    : 'cursor-default'
                }`}
              />
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}

/* ── 全页详情视图 ─────────────────────────────────── */

type DetailTab = 'overview' | 'content' | 'files';

function SkillDetailView({
  skill, onBack, installed, updatable, installedVersion, installing, onInstall,
}: {
  skill: CloudSkill;
  onBack: () => void;
  installed: boolean;
  updatable: boolean;
  installedVersion?: string;
  installing: boolean;
  onInstall: () => void;
}) {
  const [detail, setDetail] = useState<SkillDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<DetailTab>('overview');
  const [localContent, setLocalContent] = useState<string | null>(null);
  const [editBuffer, setEditBuffer] = useState<string>('');
  const [saving, setSaving] = useState(false);
  // 内容 Tab 的展示模式：preview=纯预览（默认），split=左预览+右源码同步编辑
  const [contentMode, setContentMode] = useState<'preview' | 'split'>('preview');
  // 分屏连续打字时延迟渲染左侧预览，避免长文档逐字重渲导致输入卡顿
  const deferredBuffer = useDeferredValue(editBuffer);
  // 渲染用：去掉 YAML frontmatter，避免 "name: xxx description: ..." 被当成纯文本显示
  const previewSource = useMemo(() => stripFrontmatter(deferredBuffer), [deferredBuffer]);
  const remoteContentPreview = useMemo(() => stripFrontmatter(detail?.content || ''), [detail?.content]);
  const toast = useToast();

  useEffect(() => {
    let stale = false;
    setDetailLoading(true);
    const tasks: Promise<unknown>[] = [
      getSkillDetail(skill.id)
        .then(d => { if (!stale) setDetail(d); })
        .catch(() => { if (!stale) setDetail(null); }),
    ];
    if (installed) {
      tasks.push(
        getLocalSkillContent(skill.slug)
          .then(r => {
            if (stale) return;
            const c = r.exists ? r.content : '';
            setLocalContent(c);
            setEditBuffer(c);
          })
          .catch(() => {
            if (stale) return;
            setLocalContent(null);
            setEditBuffer('');
          }),
      );
    } else {
      setLocalContent(null);
      setEditBuffer('');
    }
    Promise.all(tasks).finally(() => { if (!stale) setDetailLoading(false); });
    return () => { stale = true; };
  }, [skill.id, skill.slug, installed]);

  const dirty = installed && localContent !== null && editBuffer !== localContent;

  const handleSave = async () => {
    if (!dirty) return;
    setSaving(true);
    try {
      const r = await createSkillDirect(skill.slug, editBuffer);
      if (!r.ok) { toast.show(r.message || '保存失败'); return; }
      setLocalContent(editBuffer);
      toast.show('已保存到本地');
    } catch {
      toast.show('保存失败，请重试');
    } finally {
      setSaving(false);
    }
  };

  const handleReset = () => {
    if (localContent !== null) setEditBuffer(localContent);
  };

  const tabs: { key: DetailTab; label: string; show: boolean }[] = [
    { key: 'overview', label: '概览', show: true },
    { key: 'content', label: installed ? '指令内容（可编辑）' : '指令内容', show: installed || !!detail?.content },
    { key: 'files', label: `附件${detail?.files.length ? ` (${detail.files.length})` : ''}`, show: !!detail?.files.length },
  ];

  return (
    <div className="h-full flex flex-col">
      {/* 顶栏 */}
      <div className="shrink-0 px-8 py-5 border-b border-gray-100">
        <div className="flex items-center gap-4">
          <button
            onClick={onBack}
            className="p-1.5 rounded-lg text-gray-400 hover:text-gray-700 hover:bg-gray-100 transition-colors"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>
          <SkillIcon name={skill.name} size={48} />
          <div className="min-w-0 flex-1">
            <h1 className="text-xl font-semibold text-gray-900">{skill.name}</h1>
            <p className="text-sm text-gray-400 mt-0.5">
              {skill.slug} &middot; 云端 v{skill.version}
              {installedVersion && <> &middot; 本地 v{installedVersion}</>}
              {detail?.license && <> &middot; {detail.license}</>}
            </p>
          </div>
          {installed && updatable ? (
            <Button
              className="bg-amber-500 hover:bg-amber-600 text-white h-9 px-5 shrink-0"
              disabled={installing}
              onClick={onInstall}
              title={installedVersion ? `当前 v${installedVersion}` : undefined}
            >
              {installing
                ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> 更新中...</>
                : <><ArrowUp className="w-4 h-4 mr-1.5" strokeWidth={2.5} /> 更新到 v{skill.version}</>}
            </Button>
          ) : installed ? (
            <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-50 border border-emerald-200 text-sm font-medium text-emerald-600 shrink-0">
              <CheckCircle2 className="w-4 h-4" /> 已安装
            </div>
          ) : (
            <Button
              className="bg-indigo-600 hover:bg-indigo-700 text-white h-9 px-5 shrink-0"
              disabled={installing}
              onClick={onInstall}
            >
              {installing
                ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> 安装中...</>
                : '获取技能'}
            </Button>
          )}
        </div>

        {/* Tab 栏 */}
        <div className="flex items-center gap-6 mt-4">
          {tabs.filter(t => t.show).map(t => {
            const active = activeTab === t.key;
            return (
              <button
                key={t.key}
                onClick={() => setActiveTab(t.key)}
                className={`relative pb-2.5 text-sm font-medium transition-colors whitespace-nowrap ${
                  active ? 'text-gray-900' : 'text-gray-400 hover:text-gray-600'
                }`}
              >
                {t.label}
                {active && <span className="absolute bottom-0 left-0 right-0 h-0.5 bg-indigo-500 rounded-full" />}
              </button>
            );
          })}
        </div>
      </div>

      {/* 内容区 */}
      {detailLoading ? (
        <div className="flex-1 flex items-center justify-center">
          <Loader2 className="w-6 h-6 text-indigo-500 animate-spin" />
        </div>
      ) : (
        <ScrollArea className="flex-1">
          <div className={`px-8 py-6 ${activeTab === 'content' && installed && contentMode === 'split' ? '' : 'max-w-5xl mx-auto'}`}>

            {/* ── 概览 Tab ── */}
            {activeTab === 'overview' && (
              <div className="space-y-8">
                {/* 描述 */}
                <div>
                  <h3 className="text-sm font-semibold text-gray-700 mb-2">描述</h3>
                  <p className="text-sm text-gray-500 leading-relaxed">
                    {skill.description || NO_DESC}
                  </p>
                </div>

                {/* 统计卡片 */}
                <div className="grid grid-cols-4 gap-4">
                  {([
                    [Download, '下载量', String(skill.downloads)],
                    [Tag, '分类', skill.category || '未分类'],
                    [Shield, '可见性', skill.is_public ? '公开' : '私有'],
                    [Clock, '版本', `v${skill.version}`],
                  ] as const).map(([Icon, label, val]) => (
                    <div key={label} className="p-4 rounded-xl bg-gray-50 border border-gray-100">
                      <div className="text-xs text-gray-400 mb-1.5 flex items-center gap-1.5">
                        <Icon className="w-3.5 h-3.5" />{label}
                      </div>
                      <div className="text-base font-semibold text-gray-800">{val}</div>
                    </div>
                  ))}
                </div>

                {/* 详细属性 */}
                {detail && (
                  <div className="grid grid-cols-2 gap-x-12 gap-y-4">
                    {detail.compatibility && (
                      <div>
                        <div className="text-xs text-gray-400 mb-1 flex items-center gap-1"><Wrench className="w-3 h-3" />兼容性</div>
                        <div className="text-sm text-gray-700">{detail.compatibility}</div>
                      </div>
                    )}
                    {detail.created_at && (
                      <div>
                        <div className="text-xs text-gray-400 mb-1 flex items-center gap-1"><Clock className="w-3 h-3" />创建时间</div>
                        <div className="text-sm text-gray-700">{new Date(detail.created_at).toLocaleDateString('zh-CN')}</div>
                      </div>
                    )}
                    {detail.allowed_tools && (
                      <div className="col-span-2">
                        <div className="text-xs text-gray-400 mb-1.5 flex items-center gap-1"><Wrench className="w-3 h-3" />预授权工具</div>
                        <div className="flex flex-wrap gap-1.5">
                          {detail.allowed_tools.split(',').map(t => (
                            <span key={t.trim()} className="px-2 py-1 rounded-md bg-indigo-50 text-indigo-600 text-xs font-mono">
                              {t.trim()}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                    {detail.tags && detail.tags.length > 0 && (
                      <div className="col-span-2">
                        <div className="text-xs text-gray-400 mb-1.5 flex items-center gap-1"><Tag className="w-3 h-3" />标签</div>
                        <div className="flex flex-wrap gap-1.5">
                          {detail.tags.map(t => (
                            <span key={t} className="px-2.5 py-1 rounded-full bg-gray-100 text-gray-600 text-xs">
                              {t}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* 工作流时间线 */}
                {detail && detail.workflow_timeline.length > 0 && (
                  <div>
                    <h3 className="text-sm font-semibold text-gray-700 mb-4">工作流程</h3>
                    <div className="space-y-0">
                      {detail.workflow_timeline.map((s, i) => (
                        <div key={s.step} className="flex items-start gap-3">
                          <div className="flex flex-col items-center">
                            <div className="w-7 h-7 rounded-full bg-indigo-50 border-2 border-indigo-200 flex items-center justify-center text-xs font-bold text-indigo-500 shrink-0">
                              {s.step}
                            </div>
                            {i < detail.workflow_timeline.length - 1 && (
                              <div className="w-px h-5 bg-gray-200" />
                            )}
                          </div>
                          <span className="text-sm text-gray-700 pt-1">{s.title}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* ── 指令内容 Tab ── */}
            {activeTab === 'content' && (
              installed ? (
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-3">
                    <div className="text-xs text-gray-400 truncate">
                      本地路径：~/.gos-agent/engine/skills/{skill.slug}/SKILL.md
                      {dirty && <span className="ml-2 text-amber-500">● 未保存</span>}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {/* 模式切换：预览 / 编辑（分屏） */}
                      <div className="flex items-center rounded-md border border-gray-200 overflow-hidden h-8">
                        <button
                          onClick={() => setContentMode('preview')}
                          className={`px-2.5 h-full text-xs flex items-center gap-1 transition-colors ${
                            contentMode === 'preview'
                              ? 'bg-gray-900 text-white'
                              : 'bg-white text-gray-600 hover:bg-gray-50'
                          }`}
                          title="仅预览"
                        >
                          <Eye className="w-3 h-3" /> 预览
                        </button>
                        <button
                          onClick={() => setContentMode('split')}
                          className={`px-2.5 h-full text-xs flex items-center gap-1 border-l border-gray-200 transition-colors ${
                            contentMode === 'split'
                              ? 'bg-gray-900 text-white'
                              : 'bg-white text-gray-600 hover:bg-gray-50'
                          }`}
                          title="编辑（左预览 + 右源码）"
                        >
                          <Edit3 className="w-3 h-3" /> 编辑
                        </button>
                      </div>
                      <Button
                        variant="outline"
                        className="h-8 px-3 text-xs"
                        onClick={handleReset}
                        disabled={!dirty || saving}
                      >
                        撤销
                      </Button>
                      <Button
                        className="h-8 px-3 text-xs bg-indigo-600 hover:bg-indigo-700 text-white"
                        onClick={handleSave}
                        disabled={!dirty || saving}
                      >
                        {saving
                          ? <><Loader2 className="w-3 h-3 mr-1 animate-spin" /> 保存中</>
                          : '保存'}
                      </Button>
                    </div>
                  </div>
                  {contentMode === 'preview' ? (
                    /* 预览模式：和未安装状态一致的纯文章渲染，无盒子/无强制高度 */
                    <div className="prose prose-sm prose-gray max-w-none">
                      <MarkdownContent content={previewSource} />
                    </div>
                  ) : (
                    /* 分屏模式：左侧 deferred 渲染 + 右源码（连续打字时左侧暂缓重渲，输入丝滑） */
                    <div className="grid grid-cols-2 gap-3 h-[70vh]">
                      <div className="prose prose-sm prose-gray max-w-none p-4 rounded-lg border border-gray-200 bg-white overflow-auto">
                        <MarkdownContent content={previewSource} />
                      </div>
                      <textarea
                        value={editBuffer}
                        onChange={(e) => setEditBuffer(e.target.value)}
                        spellCheck={false}
                        className="w-full h-full p-4 rounded-lg border border-gray-200 bg-gray-50 font-mono text-[13px] leading-relaxed text-gray-800 focus:outline-none focus:ring-2 focus:ring-indigo-200 focus:border-indigo-300 resize-none"
                      />
                    </div>
                  )}
                </div>
              ) : detail?.content ? (
                <div className="prose prose-sm prose-gray max-w-none">
                  <MarkdownContent content={remoteContentPreview} />
                </div>
              ) : null
            )}

            {/* ── 附件 Tab ── */}
            {activeTab === 'files' && detail && detail.files.length > 0 && (
              <div className="space-y-3">
                {detail.files.map(f => (
                  <SkillFileItem
                    key={f.id}
                    file={f}
                    slug={skill.slug}
                    installed={installed}
                  />
                ))}
              </div>
            )}

          </div>
        </ScrollArea>
      )}
    </div>
  );
}

/* ── 主视图 ───────────────────────────────────────── */

const GRID = 'grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-3';

export function DiscoverView({ searchQuery, categories }: { searchQuery: string; categories: CloudSkillCategory[] }) {
  const [cloudSkills, setCloudSkills] = useState<CloudSkill[]>([]);
  const [activeCategory, setActiveCategory] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedSkill, setSelectedSkill] = useState<CloudSkill | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [installingId, setInstallingId] = useState<string | null>(null);
  const [installedVersionById, setInstalledVersionById] = useState<Map<string, string>>(new Map());
  const [bulkProgress, setBulkProgress] = useState<{ current: number; total: number } | null>(null);

  const toast = useToast();

  /* ── 拉取数据 ── */
  const fetchSkills = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cloud, local] = await Promise.allSettled([
        getCloudSkills(), getSkills(),
      ]);
      if (cloud.status === 'fulfilled') setCloudSkills(cloud.value);
      else setError('无法加载云端技能');
      if (local.status === 'fulfilled') {
        const versionByKey = new Map<string, string>();
        local.value.forEach(s => {
          if (s.slug) versionByKey.set(s.slug, s.version);
          versionByKey.set(s.name, s.version);
        });
        const versionById = new Map<string, string>();
        if (cloud.status === 'fulfilled') {
          cloud.value.forEach(cs => {
            const v = versionByKey.get(cs.slug) ?? versionByKey.get(cs.name);
            if (v !== undefined) versionById.set(cs.id, v);
          });
        }
        setInstalledVersionById(versionById);
      }
    } catch {
      setError('加载技能失败');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchSkills(); }, [fetchSkills]);

  /* ── 安装 / 更新 ── */
  // 纯安装逻辑：不弹 toast，仅返回结果，供单装与批装复用
  const installOne = async (skill: CloudSkill): Promise<{ ok: boolean; updated: boolean; message?: string }> => {
    const wasInstalled = installedVersionById.has(skill.id);
    try {
      const r = await installSkillLocal(skill.id);
      if (!r.ok) return { ok: false, updated: wasInstalled, message: r.message };
      setInstalledVersionById(prev => new Map(prev).set(skill.id, skill.version));
      return { ok: true, updated: wasInstalled };
    } catch {
      return { ok: false, updated: wasInstalled };
    }
  };

  const handleInstall = async (skill: CloudSkill) => {
    setInstallingId(skill.id);
    const r = await installOne(skill);
    setInstallingId(null);
    if (r.ok) {
      toast.show(r.updated ? `技能「${skill.name}」已更新到 v${skill.version}` : `技能「${skill.name}」已安装`);
    } else {
      toast.show(r.message || (r.updated ? '更新失败，请重试' : '安装失败，请重试'));
    }
  };

  // 一键安装：把当前筛选下"未安装 + 可更新"的技能串行安装，进度可见，失败继续
  const handleBulkInstall = async (pending: CloudSkill[]) => {
    if (pending.length === 0 || bulkProgress) return;
    setBulkProgress({ current: 0, total: pending.length });
    let okCount = 0;
    let failCount = 0;
    for (let i = 0; i < pending.length; i++) {
      const s = pending[i];
      setInstallingId(s.id);
      const r = await installOne(s);
      if (r.ok) okCount++;
      else failCount++;
      setBulkProgress({ current: i + 1, total: pending.length });
    }
    setInstallingId(null);
    setBulkProgress(null);
    if (failCount === 0) {
      toast.show(`已成功安装/更新 ${okCount} 个技能`);
    } else {
      toast.show(`完成 ${okCount}/${pending.length}，${failCount} 个失败`);
    }
  };

  /* ── 派生：可更新 id 集合 ── */
  const updatableIds = useMemo(() => {
    const s = new Set<string>();
    cloudSkills.forEach(cs => {
      const lv = installedVersionById.get(cs.id);
      if (lv && compareVersion(cs.version, lv) > 0) s.add(cs.id);
    });
    return s;
  }, [cloudSkills, installedVersionById]);

  const openDetail = (s: CloudSkill) => setSelectedSkill(s);

  /* ── 过滤（hooks 必须在所有 early return 之前）── */
  const filtered = useMemo(() => {
    const q = searchQuery.toLowerCase();
    const all: CloudSkill[] = [];
    for (const s of cloudSkills) {
      const matchesQ = !q || s.name.toLowerCase().includes(q) ||
        s.slug.toLowerCase().includes(q) ||
        (s.description ?? '').toLowerCase().includes(q);
      if (!matchesQ) continue;
      if (!activeCategory || s.category === activeCategory) all.push(s);
    }
    return all;
  }, [cloudSkills, searchQuery, activeCategory]);
  const categoryPills = useMemo(
    () => [
      { code: null as string | null, label: '全部技能' },
      ...categories.map(c => ({ code: c.code as string | null, label: c.label })),
    ],
    [categories],
  );

  // 当前筛选下"未安装 + 可更新"技能 — 一键安装的目标集合
  const pendingInstall = useMemo(
    () => filtered.filter(s => !installedVersionById.has(s.id) || updatableIds.has(s.id)),
    [filtered, installedVersionById, updatableIds],
  );

  /* ── 状态页 ── */
  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="w-7 h-7 text-indigo-500 animate-spin" />
      </div>
    );
  }

  if (error && !cloudSkills.length) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center">
          <AlertCircle className="w-10 h-10 text-gray-300 mx-auto mb-3" />
          <p className="text-sm text-gray-500 mb-4">{error}</p>
          <Button variant="outline" onClick={fetchSkills}>重试</Button>
        </div>
      </div>
    );
  }

  if (!cloudSkills.length) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center">
          <Terminal className="w-10 h-10 text-gray-300 mx-auto mb-3" />
          <p className="text-base font-medium text-gray-700 mb-1">暂无可用技能</p>
          <p className="text-sm text-gray-400">云端技能市场暂时为空</p>
        </div>
      </div>
    );
  }

  /* ── 详情页覆盖列表 ── */
  if (selectedSkill) {
    return (
      <SkillDetailView
        skill={selectedSkill}
        onBack={() => setSelectedSkill(null)}
        installed={installedVersionById.has(selectedSkill.id)}
        updatable={updatableIds.has(selectedSkill.id)}
        installedVersion={installedVersionById.get(selectedSkill.id)}
        installing={installingId === selectedSkill.id}
        onInstall={() => handleInstall(selectedSkill)}
      />
    );
  }

  return (
    <div className="h-full">
      <ScrollArea className="h-full">
        <div className="px-8 py-5 space-y-5">
          <section>
            <div className="flex items-center gap-6 border-b border-gray-100 mb-4">
              {categoryPills.map(item => {
                const active = activeCategory === item.code;
                return (
                  <button
                    key={item.code ?? '__all'}
                    onClick={() => setActiveCategory(activeCategory === item.code ? null : item.code)}
                    className={`relative pb-2.5 text-sm font-medium transition-colors whitespace-nowrap ${
                      active
                        ? 'text-gray-900'
                        : 'text-gray-400 hover:text-gray-600'
                    }`}
                  >
                    {item.label}
                    {active && (
                      <span className="absolute bottom-0 left-0 right-0 h-0.5 bg-gray-900 rounded-full" />
                    )}
                  </button>
                );
              })}
              <div className="ml-auto pb-2.5 flex items-center gap-3">
                <span className="text-xs text-gray-400">
                  {filtered.length} 个技能
                </span>
                {pendingInstall.length > 0 && (
                  <button
                    onClick={() => handleBulkInstall(pendingInstall)}
                    disabled={bulkProgress !== null}
                    className="flex items-center gap-1.5 h-7 px-3 rounded-md bg-indigo-50 hover:bg-indigo-100 text-indigo-600 text-xs font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    title={`一键安装当前分类下 ${pendingInstall.length} 个待装/可更新技能`}
                  >
                    {bulkProgress ? (
                      <>
                        <Loader2 className="w-3 h-3 animate-spin" />
                        安装中 {bulkProgress.current}/{bulkProgress.total}
                      </>
                    ) : (
                      <>
                        <DownloadCloud className="w-3 h-3" />
                        一键安装 ({pendingInstall.length})
                      </>
                    )}
                  </button>
                )}
              </div>
            </div>
            <div className={GRID}>
              {filtered.map(s => (
                <SkillCard
                  key={s.id}
                  skill={s}
                  installed={installedVersionById.has(s.id)}
                  updatable={updatableIds.has(s.id)}
                  installing={installingId === s.id}
                  onClick={() => openDetail(s)}
                  onAction={() => handleInstall(s)}
                />
              ))}
            </div>
          </section>
        </div>
      </ScrollArea>
    </div>
  );
}
