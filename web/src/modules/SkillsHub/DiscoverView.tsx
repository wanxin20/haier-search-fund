import { useState, useEffect, useCallback, useMemo } from 'react';
import {
  Loader2, CheckCircle2, AlertCircle, Terminal, Check,
  FileText, Shield, Wrench, Tag, Clock, Download, ArrowLeft,
} from 'lucide-react';
import { Button } from '../../components/ui/button';
import { ScrollArea } from '../../components/ui/scroll-area';
import { getCloudSkills, type CloudSkill, type CloudSkillCategory } from '../../lib/cloud-api';
import { formatSize } from '../../lib/utils';
import { getSkillDetail, type SkillDetail } from '../../lib/services/cloud-skills';
import { getSkills, installSkillLocal } from '../../lib/api';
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
  skill, installed, installing, onClick, onInstall,
}: {
  skill: CloudSkill;
  installed: boolean;
  installing?: boolean;
  onClick: () => void;
  onInstall?: () => void;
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
      {/* 已安装标记 — 右上角小绿点 */}
      {installed && (
        <span className="absolute top-2.5 right-2.5 w-4 h-4 rounded-full bg-emerald-50 flex items-center justify-center">
          <Check className="w-2.5 h-2.5 text-emerald-500" strokeWidth={3} />
        </span>
      )}
      {/* 安装按钮 — 悬停出现 */}
      {!installed && onInstall && (
        <button
          className="absolute top-2.5 right-2.5 opacity-0 group-hover:opacity-100 transition-opacity w-6 h-6 rounded-md bg-indigo-50 hover:bg-indigo-100 flex items-center justify-center text-indigo-500 text-sm leading-none"
          onClick={(e) => { e.stopPropagation(); onInstall(); }}
          disabled={!!installing}
          aria-label="安装"
        >
          {installing ? <Loader2 className="w-3 h-3 animate-spin" /> : '+'}
        </button>
      )}
    </div>
  );
}

/* ── 全页详情视图 ─────────────────────────────────── */

type DetailTab = 'overview' | 'content' | 'files';

function SkillDetailView({
  skill, onBack, installed, installing, onInstall,
}: {
  skill: CloudSkill;
  onBack: () => void;
  installed: boolean;
  installing: boolean;
  onInstall: () => void;
}) {
  const [detail, setDetail] = useState<SkillDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<DetailTab>('overview');

  useEffect(() => {
    let stale = false;
    setDetailLoading(true);
    getSkillDetail(skill.id)
      .then(d => { if (!stale) setDetail(d); })
      .catch(() => { if (!stale) setDetail(null); })
      .finally(() => { if (!stale) setDetailLoading(false); });
    return () => { stale = true; };
  }, [skill.id]);

  const tabs: { key: DetailTab; label: string; show: boolean }[] = [
    { key: 'overview', label: '概览', show: true },
    { key: 'content', label: '指令内容', show: !!detail?.content },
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
              {skill.slug} &middot; v{skill.version}
              {detail?.license && <> &middot; {detail.license}</>}
            </p>
          </div>
          {installed ? (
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
          <div className="px-8 py-6 max-w-4xl">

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
            {activeTab === 'content' && detail?.content && (
              <div className="prose prose-sm prose-gray max-w-none">
                <MarkdownContent content={detail.content} />
              </div>
            )}

            {/* ── 附件 Tab ── */}
            {activeTab === 'files' && detail && detail.files.length > 0 && (
              <div className="space-y-3">
                {detail.files.map(f => (
                  <div key={f.id} className="flex items-center gap-3 p-4 rounded-xl bg-gray-50 border border-gray-100">
                    <div className="w-10 h-10 rounded-lg bg-white border border-gray-200 flex items-center justify-center shrink-0">
                      <FileText className="w-5 h-5 text-gray-400" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-medium text-gray-700 truncate">{f.file_name}</div>
                      <div className="text-xs text-gray-400 mt-0.5">
                        {f.file_type} &middot; {formatSize(f.size)}
                        {f.file_path && <> &middot; {f.file_path}</>}
                      </div>
                    </div>
                  </div>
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
  const [installedIds, setInstalledIds] = useState<Set<string>>(new Set());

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
        const names = new Set(local.value.map(s => s.name));
        const ids = new Set<string>();
        if (cloud.status === 'fulfilled') {
          cloud.value.forEach(cs => {
            if (names.has(cs.name) || names.has(cs.slug)) ids.add(cs.id);
          });
        }
        setInstalledIds(ids);
      }
    } catch {
      setError('加载技能失败');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchSkills(); }, [fetchSkills]);

  /* ── 安装 ── */
  const handleInstall = async (skill: CloudSkill) => {
    setInstallingId(skill.id);
    try {
      const r = await installSkillLocal(skill.id);
      if (!r.ok) { toast.show(r.message || '安装失败'); return; }
      setInstalledIds(prev => new Set(prev).add(skill.id));
      toast.show(`技能「${skill.name}」已安装`);
    } catch {
      toast.show('安装失败，请重试');
    } finally {
      setInstallingId(null);
    }
  };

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
        installed={installedIds.has(selectedSkill.id)}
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
              <span className="text-xs text-gray-400 ml-auto pb-2.5">
                {filtered.length} 个技能
              </span>
            </div>
            <div className={GRID}>
              {filtered.map(s => (
                <SkillCard
                  key={s.id}
                  skill={s}
                  installed={installedIds.has(s.id)}
                  installing={installingId === s.id}
                  onClick={() => openDetail(s)}
                  onInstall={() => handleInstall(s)}
                />
              ))}
            </div>
          </section>
        </div>
      </ScrollArea>
    </div>
  );
}
