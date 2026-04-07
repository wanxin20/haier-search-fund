import { useState, useEffect, useCallback, useMemo } from 'react';
import {
  Loader2, CheckCircle2, AlertCircle, Terminal,
  ChevronDown, ChevronUp, Check,
} from 'lucide-react';
import { Button } from '../../components/ui/button';
import { ScrollArea } from '../../components/ui/scroll-area';
import {
  Sheet, SheetContent, SheetHeader, SheetTitle,
} from '../../components/ui/sheet';
import { getCloudSkills, type CloudSkill, type CloudSkillCategory } from '../../lib/cloud-api';
import { getSkills, installSkillLocal } from '../../lib/api';
import { useToast } from '../../hooks/useToast';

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

/* ── 详情抽屉 ─────────────────────────────────────── */

function DetailSheet({
  skill, open, onOpenChange, installed, installing, onInstall,
}: {
  skill: CloudSkill | null;
  open: boolean;
  onOpenChange: (v: boolean) => void;
  installed: boolean;
  installing: boolean;
  onInstall: () => void;
}) {
  if (!skill) return null;
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="bg-white border-gray-200">
        <SheetHeader className="pb-0">
          <div className="flex items-center gap-4">
            <SkillIcon name={skill.name} size={44} />
            <div className="min-w-0">
              <SheetTitle className="text-gray-900 text-lg">
                {skill.name}
              </SheetTitle>
              <p className="text-xs text-gray-400 mt-1">
                {skill.slug} &middot; v{skill.version}
              </p>
            </div>
          </div>
        </SheetHeader>

        <div className="px-4 mt-4 space-y-5">
          <p className="text-sm text-gray-500 leading-relaxed">
            {skill.description || NO_DESC}
          </p>

          <div className="grid grid-cols-3 gap-3">
            {([
              ['下载量', String(skill.downloads)],
              ['分类', skill.category || '未分类'],
              ['可见性', skill.is_public ? '公开' : '私有'],
            ] as const).map(([label, val]) => (
              <div key={label} className="p-3 rounded-lg bg-gray-50 border border-gray-100">
                <div className="text-[11px] text-gray-400 mb-1">{label}</div>
                <div className="text-sm font-semibold text-gray-800">{val}</div>
              </div>
            ))}
          </div>

          {installed ? (
            <div className="flex items-center gap-2 px-4 py-3 rounded-lg bg-emerald-50 border border-emerald-200 text-sm font-medium text-emerald-600">
              <CheckCircle2 className="w-4 h-4" /> 已安装
            </div>
          ) : (
            <Button
              className="w-full bg-indigo-600 hover:bg-indigo-700 text-white h-10"
              disabled={installing}
              onClick={onInstall}
            >
              {installing
                ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> 安装中...</>
                : '获取技能'}
            </Button>
          )}
        </div>
      </SheetContent>
    </Sheet>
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
  const [expanded, setExpanded] = useState(false);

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

  /* ── 过滤 & 分区（hooks 必须在所有 early return 之前）── */
  const { installedSkills, filtered } = useMemo(() => {
    const q = searchQuery.toLowerCase();
    const installed: CloudSkill[] = [];
    const all: CloudSkill[] = [];
    for (const s of cloudSkills) {
      const matchesQ = !q || s.name.toLowerCase().includes(q) ||
        s.slug.toLowerCase().includes(q) ||
        (s.description ?? '').toLowerCase().includes(q);
      if (!matchesQ) continue;
      if (installedIds.has(s.id)) installed.push(s);
      if (!activeCategory || s.category === activeCategory) all.push(s);
    }
    return { installedSkills: installed, filtered: all };
  }, [cloudSkills, searchQuery, activeCategory, installedIds]);
  const visibleInstalled = expanded ? installedSkills : installedSkills.slice(0, 8);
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

  return (
    <div className="h-full relative">
      <ScrollArea className="h-full">
        <div className="px-8 py-5 space-y-5">

          {/* ── 已安装区域 ── */}
          {installedSkills.length > 0 && (
            <section>
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2.5">
                  <h2 className="text-base font-semibold text-gray-800">已安装</h2>
                  <span className="text-xs text-gray-500 bg-gray-100 px-2 py-0.5 rounded-full font-medium">
                    {installedSkills.length}
                  </span>
                </div>
                {installedSkills.length > 8 && (
                  <button
                    onClick={() => setExpanded(v => !v)}
                    className="text-xs text-gray-400 hover:text-gray-600 flex items-center gap-1 transition-colors"
                  >
                    {expanded ? '收起' : '显示更多'}
                    {expanded
                      ? <ChevronUp className="w-3 h-3" />
                      : <ChevronDown className="w-3 h-3" />}
                  </button>
                )}
              </div>
              <div className={GRID}>
                {visibleInstalled.map(s => (
                  <SkillCard
                    key={s.id}
                    skill={s}
                    installed
                    onClick={() => openDetail(s)}
                  />
                ))}
              </div>
            </section>
          )}

          {installedSkills.length > 0 && (
            <div className="border-t border-gray-100" />
          )}

          {/* ── 类别 tab 栏 ── */}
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

      {/* ── 详情抽屉 ── */}
      <DetailSheet
        skill={selectedSkill}
        open={selectedSkill !== null}
        onOpenChange={(v) => { if (!v) setSelectedSkill(null); }}
        installed={selectedSkill ? installedIds.has(selectedSkill.id) : false}
        installing={selectedSkill ? installingId === selectedSkill.id : false}
        onInstall={() => selectedSkill && handleInstall(selectedSkill)}
      />
    </div>
  );
}
