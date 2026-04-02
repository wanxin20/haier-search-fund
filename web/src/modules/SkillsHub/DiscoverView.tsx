import { useState, useEffect, useCallback, useRef } from 'react';
import { Download, Terminal, Loader2, CheckCircle2, AlertCircle } from 'lucide-react';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { getCloudSkills, type CloudSkill } from '../../lib/cloud-api';
import { getSkills, installSkillLocal, type SkillInfo } from '../../lib/api';
import { useToast } from '../../hooks/useToast';

export function DiscoverView({ selectedSkill, setSelectedSkill, searchQuery }: {
  selectedSkill: CloudSkill | null;
  setSelectedSkill: (s: CloudSkill | null) => void;
  searchQuery: string;
}) {
  const [cloudSkills, setCloudSkills] = useState<CloudSkill[]>([]);
  const [localSkills, setLocalSkills] = useState<SkillInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [installingId, setInstallingId] = useState<string | null>(null);
  const [installedIds, setInstalledIds] = useState<Set<string>>(new Set());
  const hasAutoSelected = useRef(false);

  const fetchSkills = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cloud, local] = await Promise.allSettled([
        getCloudSkills(),
        getSkills(),
      ]);
      if (cloud.status === 'fulfilled') {
        setCloudSkills(cloud.value);
      } else {
        setError('无法加载云端技能');
      }
      if (local.status === 'fulfilled') {
        setLocalSkills(local.value);
        const installedNames = new Set(local.value.map(s => s.name));
        const alreadyInstalled = new Set<string>();
        if (cloud.status === 'fulfilled') {
          for (const cs of cloud.value) {
            if (installedNames.has(cs.name) || installedNames.has(cs.slug)) {
              alreadyInstalled.add(cs.id);
            }
          }
        }
        setInstalledIds(alreadyInstalled);
      }
      if (!hasAutoSelected.current && cloud.status === 'fulfilled' && cloud.value.length > 0) {
        hasAutoSelected.current = true;
        setSelectedSkill(cloud.value[0]);
      }
    } catch {
      setError('加载技能失败');
    } finally {
      setLoading(false);
    }
  }, [setSelectedSkill]);

  useEffect(() => {
    fetchSkills();
  }, [fetchSkills]);

  const toast = useToast();

  const handleInstall = async (skill: CloudSkill) => {
    setInstallingId(skill.id);
    try {
      const result = await installSkillLocal(skill.id);
      if (!result.ok) {
        toast.show(result.message || '安装失败，请重试');
        return;
      }
      setInstalledIds(prev => new Set(prev).add(skill.id));
      try {
        const updated = await getSkills();
        setLocalSkills(updated);
      } catch { /* non-critical */ }
      toast.show(`技能「${skill.name}」已安装`);
    } catch {
      toast.show('安装失败，请重试');
    } finally {
      setInstallingId(null);
    }
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center">
          <Loader2 className="w-8 h-8 text-indigo-400 animate-spin mx-auto mb-4" />
          <p className="text-sm text-zinc-400">加载技能中...</p>
        </div>
      </div>
    );
  }

  if (error && cloudSkills.length === 0) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center max-w-sm">
          <AlertCircle className="w-10 h-10 text-zinc-600 mx-auto mb-4" />
          <p className="text-sm text-zinc-400 mb-4">{error}</p>
          <Button variant="outline" onClick={fetchSkills} className="border-zinc-700 text-zinc-300 hover:bg-zinc-800">
            重试
          </Button>
        </div>
      </div>
    );
  }

  if (cloudSkills.length === 0) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center max-w-sm">
          <Terminal className="w-10 h-10 text-zinc-600 mx-auto mb-4" />
          <p className="text-lg font-medium text-zinc-300 mb-2">暂无可用技能</p>
          <p className="text-sm text-zinc-500">云端技能市场暂时为空，请稍后再来。</p>
        </div>
      </div>
    );
  }

  const filtered = searchQuery
    ? cloudSkills.filter((s) => {
        const q = searchQuery.toLowerCase();
        return s.name.toLowerCase().includes(q) || s.slug.toLowerCase().includes(q) || (s.description ?? '').toLowerCase().includes(q);
      })
    : cloudSkills;

  return (
    <div className="flex h-full">
      {/* Main Grid */}
      <ScrollArea className="flex-1">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-3 gap-6 pb-20 p-8">
          {filtered.map((skill) => {
            const isInstalled = installedIds.has(skill.id);
            const isInstalling = installingId === skill.id;
            return (
              <div
                key={skill.id}
                onClick={() => setSelectedSkill(skill)}
                className={`group rounded-xl border transition-all cursor-pointer overflow-hidden flex flex-col h-[280px] ${
                  selectedSkill?.id === skill.id
                    ? 'bg-zinc-900 border-indigo-500 shadow-[0_0_15px_rgba(99,102,241,0.2)]'
                    : 'border-zinc-800 bg-zinc-900/50 hover:bg-zinc-900 hover:border-indigo-500/50'
                }`}
              >
                <div className="p-5 flex-1 flex flex-col">
                  <div className="flex justify-between items-start mb-4">
                    <div className="w-12 h-12 rounded-lg flex items-center justify-center border bg-indigo-500/10 border-indigo-500/20">
                      <Terminal className="w-6 h-6 text-indigo-400" />
                    </div>
                    <div className="flex flex-col items-end gap-1">
                      <Badge variant="outline" className="bg-zinc-950 border-zinc-800 text-zinc-400">{skill.version}</Badge>
                      {skill.status === 'published' && (
                        <Badge className="bg-emerald-500/20 text-emerald-400 border-emerald-500/50 text-[10px] h-4">PUBLIC</Badge>
                      )}
                    </div>
                  </div>
                  <h3 className="text-lg font-semibold text-zinc-100 mb-2 group-hover:text-indigo-400 transition-colors">{skill.name}</h3>
                  <p className="text-sm text-zinc-400 line-clamp-3 mb-4 flex-1">
                    {skill.description || '暂无描述'}
                  </p>
                  <div className="flex flex-wrap gap-2 mt-auto">
                    <Badge variant="secondary" className="bg-indigo-500/10 text-indigo-400 hover:bg-indigo-500/20">{skill.slug}</Badge>
                  </div>
                </div>
                <div className="h-12 border-t border-zinc-200/60 bg-zinc-50/80 px-5 flex items-center justify-between">
                  <div className="flex items-center gap-4 text-sm text-zinc-500">
                    <span className="flex items-center gap-1"><Download className="w-4 h-4" /> {skill.downloads}</span>
                  </div>
                  {isInstalled ? (
                    <Badge className="bg-emerald-50 text-emerald-600 border-emerald-200">
                      <CheckCircle2 className="w-3 h-3 mr-1" /> 已安装
                    </Badge>
                  ) : (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-8 text-indigo-600 hover:text-indigo-700 hover:bg-indigo-50"
                      disabled={isInstalling}
                      onClick={(e) => { e.stopPropagation(); handleInstall(skill); }}
                    >
                      {isInstalling ? (
                        <><Loader2 className="w-3 h-3 mr-1 animate-spin" /> 安装中...</>
                      ) : (
                        '获取技能'
                      )}
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </ScrollArea>

      {/* Detail Sidebar */}
      {selectedSkill && (
        <div className="w-96 border-l border-zinc-800 bg-zinc-900/50 flex flex-col shrink-0">
          <ScrollArea className="flex-1">
           <div className="p-6">
            <div className="flex items-center gap-4 mb-6">
              <div className="w-16 h-16 rounded-xl flex items-center justify-center shrink-0 border bg-indigo-500/10 border-indigo-500/20">
                <Terminal className="w-8 h-8 text-indigo-400" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-zinc-100">{selectedSkill.name}</h2>
                <div className="flex items-center gap-2 mt-1 text-sm text-zinc-400">
                  <span>{selectedSkill.slug}</span>
                  <span>·</span>
                  <span>{selectedSkill.version}</span>
                </div>
              </div>
            </div>

            <div className="space-y-6">
              <div>
                <h3 className="text-sm font-medium text-zinc-200 mb-2">描述</h3>
                <p className="text-sm text-zinc-400 leading-relaxed">
                  {selectedSkill.description || '暂无描述'}
                </p>
              </div>

              <div>
                <h3 className="text-sm font-medium text-zinc-200 mb-2">状态</h3>
                <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                  <Badge variant="outline" className={
                    selectedSkill.status === 'published'
                      ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/50'
                      : 'bg-zinc-800 text-zinc-400 border-zinc-700'
                  }>
                    {selectedSkill.status === 'published' ? '已发布' : selectedSkill.status}
                  </Badge>
                </div>
              </div>

              <div>
                <h3 className="text-sm font-medium text-zinc-200 mb-2">统计数据</h3>
                <div className="grid grid-cols-2 gap-4">
                  <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                    <div className="text-xs text-zinc-500 mb-1">下载量</div>
                    <div className="text-lg font-semibold text-zinc-200">{selectedSkill.downloads}</div>
                  </div>
                  <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-950">
                    <div className="text-xs text-zinc-500 mb-1">可见性</div>
                    <div className="text-lg font-semibold text-zinc-200">{selectedSkill.is_public ? '公开' : '私有'}</div>
                  </div>
                </div>
              </div>

              {localSkills.length > 0 && (
                <div>
                  <h3 className="text-sm font-medium text-zinc-200 mb-2">已安装技能 ({localSkills.length})</h3>
                  <div className="space-y-2">
                    {localSkills.map((ls) => (
                      <div key={ls.name} className="p-3 rounded-lg border border-zinc-800 bg-zinc-950 flex items-center justify-between">
                        <div className="min-w-0 flex-1">
                          <div className="text-sm text-zinc-300 truncate">{ls.name}</div>
                          <div className="text-xs text-zinc-500">{ls.version}</div>
                        </div>
                        <Badge className={ls.enabled ? 'bg-emerald-500/20 text-emerald-400 border-emerald-500/50' : 'bg-zinc-800 text-zinc-500'}>
                          {ls.enabled ? '启用' : '禁用'}
                        </Badge>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
           </div>
          </ScrollArea>
          <div className="p-6 border-t border-zinc-800 bg-zinc-950 shrink-0">
            {installedIds.has(selectedSkill.id) ? (
              <Button disabled className="w-full bg-emerald-600/20 text-emerald-400 border border-emerald-500/50 h-10 cursor-default">
                <CheckCircle2 className="w-4 h-4 mr-2" /> 已安装
              </Button>
            ) : (
              <Button
                className="w-full bg-indigo-600 hover:bg-indigo-700 text-white h-10"
                disabled={installingId === selectedSkill.id}
                onClick={() => handleInstall(selectedSkill)}
              >
                {installingId === selectedSkill.id ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> 安装中...</>
                ) : (
                  '获取技能'
                )}
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
