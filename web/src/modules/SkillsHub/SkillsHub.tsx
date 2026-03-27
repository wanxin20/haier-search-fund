import { useState, useEffect, useCallback } from 'react';
import { Search, Plus, Download, Terminal, Loader2, CheckCircle2, Play, AlertCircle } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Tabs, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { getCloudSkills, installSkill, type CloudSkill } from '../../lib/cloud-api';
import { getSkills, installLocalSkill, type SkillInfo } from '../../lib/api';
import { useProjectContext } from '../../contexts/ProjectContext';
import { useToast } from '../../hooks/useToast';

export function SkillsHub() {
  const [view, setView] = useState<'discover' | 'builder'>('discover');
  const [selectedSkill, setSelectedSkill] = useState<CloudSkill | null>(null);
  const [skillSearch, setSkillSearch] = useState('');

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 overflow-hidden">
      {/* Header */}
      <div className="h-16 border-b border-zinc-800 flex items-center justify-between px-8 shrink-0 bg-zinc-900/50">
        <div className="flex items-center gap-4">
          <h1 className="text-xl font-semibold text-zinc-100">技能中心</h1>
          <div className="h-6 w-px bg-zinc-800 mx-2"></div>
          <Tabs value={view} onValueChange={(v) => setView(v as 'discover' | 'builder')} className="w-[200px]">
            <TabsList className="grid w-full grid-cols-2 bg-zinc-900 border border-zinc-800">
              <TabsTrigger value="discover" className="text-zinc-400 hover:text-white transition-colors">发现</TabsTrigger>
              <TabsTrigger value="builder" className="text-zinc-400 hover:text-white transition-colors">构建器</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>

        {view === 'discover' && (
          <div className="flex items-center gap-4">
            <div className="relative w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-zinc-400" />
              <Input
                placeholder="搜索技能..."
                value={skillSearch}
                onChange={(e) => setSkillSearch(e.target.value)}
                className="pl-9 bg-zinc-900 border-zinc-800 h-9"
              />
            </div>
            <Button onClick={() => setView('builder')} className="bg-indigo-600 hover:bg-indigo-700 text-white h-9">
              <Plus className="w-4 h-4 mr-2" />
              创建技能
            </Button>
          </div>
        )}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-hidden relative">
        {view === 'discover' ? (
          <DiscoverView
            selectedSkill={selectedSkill}
            setSelectedSkill={setSelectedSkill}
            searchQuery={skillSearch}
          />
        ) : (
          <BuilderView />
        )}
      </div>
    </div>
  );
}

function DiscoverView({ selectedSkill, setSelectedSkill, searchQuery }: {
  selectedSkill: CloudSkill | null,
  setSelectedSkill: (s: CloudSkill | null) => void,
  searchQuery: string,
}) {
  const { activeProject } = useProjectContext();
  const [cloudSkills, setCloudSkills] = useState<CloudSkill[]>([]);
  const [localSkills, setLocalSkills] = useState<SkillInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [installingId, setInstallingId] = useState<string | null>(null);
  const [installedIds, setInstalledIds] = useState<Set<string>>(new Set());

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
        // Mark already-installed skills based on matching names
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
      // Auto-select first skill on initial load only
      if (cloud.status === 'fulfilled' && cloud.value.length > 0) {
        setSelectedSkill(cloud.value[0]);
      }
    } catch {
      setError('加载技能失败');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchSkills();
  }, [fetchSkills]);

  const toast = useToast();

  const handleInstall = async (skill: CloudSkill) => {
    if (!activeProject) return;
    setInstallingId(skill.id);
    try {
      // 1. Register on cloud
      await installSkill(skill.id, activeProject.id);
      // 2. Trigger local registry scan so the skill is available to Agent
      try {
        await installLocalSkill(skill.slug || skill.name);
      } catch {
        // Local install may fail if skill has no downloadable package — still mark as installed
      }
      setInstalledIds(prev => new Set(prev).add(skill.id));
      // 3. Refresh local skills list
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
                <div className="h-12 border-t border-zinc-800 bg-zinc-950/50 px-5 flex items-center justify-between">
                  <div className="flex items-center gap-4 text-sm text-zinc-400">
                    <span className="flex items-center gap-1"><Download className="w-4 h-4" /> {skill.downloads}</span>
                  </div>
                  {isInstalled ? (
                    <Badge className="bg-emerald-500/20 text-emerald-400 border-emerald-500/50">
                      <CheckCircle2 className="w-3 h-3 mr-1" /> 已安装
                    </Badge>
                  ) : (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-8 text-indigo-400 hover:text-indigo-300 hover:bg-indigo-500/10"
                      disabled={isInstalling || !activeProject}
                      onClick={(e) => { e.stopPropagation(); handleInstall(skill); }}
                    >
                      {isInstalling ? (
                        <><Loader2 className="w-3 h-3 mr-1 animate-spin" /> 安装中...</>
                      ) : (
                        '添加至工作区'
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
                  <h3 className="text-sm font-medium text-zinc-200 mb-2">本地已安装技能</h3>
                  <div className="space-y-2">
                    {localSkills.map((ls) => (
                      <div key={ls.name} className="p-3 rounded-lg border border-zinc-800 bg-zinc-950 flex items-center justify-between">
                        <div>
                          <div className="text-sm text-zinc-300">{ls.name}</div>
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
                disabled={installingId === selectedSkill.id || !activeProject}
                onClick={() => handleInstall(selectedSkill)}
              >
                {installingId === selectedSkill.id ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> 安装中...</>
                ) : !activeProject ? (
                  '请先选择项目'
                ) : (
                  '添加至工作区'
                )}
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}


function BuilderView() {
  const [step, setStep] = useState(1);

  const [builderForm, setBuilderForm] = useState({
    name: '',
    version: '1.0.0',
    description: '',
    type: 'internal' as 'internal' | 'external',
    category: 'utility',
    timeout: 30,
    memory: 256,
  });

  const updateField = <K extends keyof typeof builderForm>(
    field: K,
    value: (typeof builderForm)[K],
  ) => {
    setBuilderForm(prev => ({ ...prev, [field]: value }));
  };

  const [errors, setErrors] = useState<Record<string, string>>({});

  const validateForm = () => {
    const e: Record<string, string> = {};
    if (!/^[a-z][a-z0-9_]{1,63}$/.test(builderForm.name)) {
      e.name = '名称必须以小写字母开头，仅含小写字母、数字、下划线，2-64字符';
    }
    if (!/^\d+\.\d+\.\d+$/.test(builderForm.version)) {
      e.version = '版本号格式：x.y.z';
    }
    if (!builderForm.description.trim()) {
      e.description = '描述不能为空';
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  return (
    <div className="flex flex-col h-full">
      {/* Wizard Header */}
      <div className="h-20 border-b border-zinc-800 bg-zinc-900/30 flex items-center justify-center px-8 shrink-0">
        <div className="flex items-center w-full max-w-3xl">
          <StepIndicator num={1} label="意图与配置" active={step >= 1} current={step === 1} />
          <div className={`flex-1 h-px mx-4 ${step >= 2 ? 'bg-indigo-500' : 'bg-zinc-800'}`}></div>
          <StepIndicator num={2} label="脚本与逻辑" active={step >= 2} current={step === 2} />
          <div className={`flex-1 h-px mx-4 ${step >= 3 ? 'bg-indigo-500' : 'bg-zinc-800'}`}></div>
          <StepIndicator num={3} label="评估与发布" active={step >= 3} current={step === 3} />
        </div>
      </div>

      {/* Step Content */}
      <div className="flex-1 overflow-hidden relative bg-zinc-950">
        {step === 1 && (
          <ScrollArea className="h-full">
            <div className="max-w-2xl mx-auto space-y-8 pb-20 p-8">
              <div>
                <h2 className="text-2xl font-bold text-zinc-100 mb-2">意图与配置</h2>
                <p className="text-zinc-400">定义新技能的核心目的和所需权限。</p>
              </div>

              <div className="space-y-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium text-zinc-300">技能名称</label>
                  <Input
                    placeholder="例如：invoice_parser_skill"
                    className="bg-zinc-900 border-zinc-800 h-10"
                    value={builderForm.name}
                    onChange={e => updateField('name', e.target.value)}
                  />
                  {errors.name && <p className="text-xs text-red-400 mt-1">{errors.name}</p>}
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium text-zinc-300">系统提示词</label>
                  <textarea
                    className="w-full bg-zinc-900 border border-zinc-800 rounded-md p-3 text-sm text-zinc-100 min-h-[150px] focus:ring-1 focus:ring-indigo-500 focus:border-indigo-500 outline-none resize-y"
                    placeholder="你是一个解析发票的专家。提取总金额、日期和供应商名称..."
                    value={builderForm.description}
                    onChange={e => updateField('description', e.target.value)}
                  />
                  {errors.description && <p className="text-xs text-red-400 mt-1">{errors.description}</p>}
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium text-zinc-300">挂载 MCP 连接器</label>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="p-3 rounded-lg border border-indigo-500/50 bg-indigo-500/10 flex items-center justify-between cursor-pointer">
                      <span className="text-sm text-indigo-300">企业 ERP</span>
                      <CheckCircle2 className="w-4 h-4 text-indigo-400" />
                    </div>
                    <div className="p-3 rounded-lg border border-zinc-800 bg-zinc-900 flex items-center justify-between cursor-pointer hover:border-zinc-700">
                      <span className="text-sm text-zinc-400">Salesforce CRM</span>
                      <div className="w-4 h-4 rounded-full border border-zinc-600"></div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </ScrollArea>
        )}

        {step === 2 && (
          <div className="flex h-full">
            {/* Web IDE */}
            <div className="flex-1 flex flex-col border-r border-zinc-800">
              <div className="h-10 bg-zinc-900 border-b border-zinc-800 flex items-center px-4">
                <span className="text-xs font-mono text-zinc-400">main.py</span>
              </div>
              <div className="flex-1 bg-[#1e1e1e] p-4 font-mono text-sm text-zinc-300 overflow-auto">
                <pre>
<span className="text-pink-400">def</span> <span className="text-blue-400">execute_skill</span>(context, mcp_client):
    <span className="text-green-400">"""
    Main entry point for the skill.
    """</span>
    <span className="text-pink-400">try</span>:
        <span className="text-green-400"># Parse context</span>
        data = context.get(<span className="text-amber-300">'input_data'</span>)

        <span className="text-green-400"># Call ERP MCP</span>
        result = mcp_client.call(<span className="text-amber-300">'erp'</span>, <span className="text-amber-300">'/api/v1/query'</span>, data)

        <span className="text-pink-400">return</span> {"{"}
            <span className="text-amber-300">'status'</span>: <span className="text-amber-300">'success'</span>,
            <span className="text-amber-300">'data'</span>: result
        {"}"}
    <span className="text-pink-400">except</span> Exception <span className="text-pink-400">as</span> e:
        <span className="text-pink-400">return</span> {"{"}<span className="text-amber-300">'status'</span>: <span className="text-amber-300">'error'</span>, <span className="text-amber-300">'message'</span>: <span className="text-blue-400">str</span>(e){"}"}
                </pre>
              </div>
            </div>
            {/* Console */}
            <div className="w-96 flex flex-col bg-black">
              <div className="h-10 bg-zinc-900 border-b border-zinc-800 flex items-center px-4 justify-between">
                <span className="text-xs font-mono text-zinc-400">终端</span>
                <Button variant="ghost" size="sm" className="h-6 text-xs text-emerald-400 hover:text-emerald-300 hover:bg-emerald-500/10">
                  <Play className="w-3 h-3 mr-1" /> 运行测试
                </Button>
              </div>
              <div className="flex-1 p-4 font-mono text-xs text-zinc-400 overflow-auto">
                <div>$ python test_runner.py</div>
                <div className="text-emerald-400 mt-2">测试通过: 1/1</div>
                <div className="mt-1">执行时间: 1.2s</div>
              </div>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="flex h-full items-center justify-center p-8">
            <div className="max-w-md w-full p-8 rounded-2xl border border-zinc-800 bg-zinc-900/50 text-center">
              <div className="w-20 h-20 mx-auto rounded-full bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center mb-6 relative">
                <div className="absolute inset-0 rounded-full border-t-2 border-indigo-500 animate-spin"></div>
                <Terminal className="w-8 h-8 text-indigo-400" />
              </div>
              <h2 className="text-2xl font-bold text-zinc-100 mb-2">在沙盒中评估</h2>
              <p className="text-zinc-400 mb-8">正在隔离的 Podman 容器中运行黄金数据集...</p>

              <div className="space-y-4 text-left">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-zinc-300 flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" /> 语法检查</span>
                  <span className="text-emerald-400">通过</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-zinc-300 flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" /> MCP 授权测试</span>
                  <span className="text-emerald-400">通过</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-zinc-300 flex items-center gap-2"><Loader2 className="w-4 h-4 text-amber-500 animate-spin" /> 数据集评估 (45/100)</span>
                  <span className="text-amber-400">运行中...</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Wizard Footer */}
      <div className="h-16 border-t border-zinc-800 bg-zinc-900/50 flex items-center justify-between px-8 shrink-0">
        <Button
          variant="outline"
          onClick={() => setStep(Math.max(1, step - 1))}
          disabled={step === 1}
          className="border-zinc-700 text-zinc-300 hover:bg-zinc-800 hover:text-white"
        >
          上一步
        </Button>
        <Button
          onClick={() => {
            if (step === 1) {
              if (validateForm()) setStep(2);
            } else {
              setStep(Math.min(3, step + 1));
            }
          }}
          disabled={step === 3}
          className="bg-indigo-600 hover:bg-indigo-700 text-white"
        >
          {step === 2 ? '运行评估' : '下一步'}
        </Button>
      </div>
    </div>
  );
}

function StepIndicator({ num, label, active, current }: { num: number, label: string, active: boolean, current: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold transition-colors ${
        active
          ? 'bg-indigo-600 text-white shadow-[0_0_10px_rgba(79,70,229,0.5)]'
          : 'bg-zinc-800 text-zinc-400 border border-zinc-700'
      }`}>
        {num}
      </div>
      <span className={`text-sm font-medium ${current ? 'text-zinc-100' : (active ? 'text-zinc-300' : 'text-zinc-400')}`}>
        {label}
      </span>
    </div>
  );
}
