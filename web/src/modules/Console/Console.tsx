import { useState, useEffect, useCallback } from 'react';
import { Terminal, Activity, Server, Shield, Cpu, HardDrive, Network, AlertTriangle, CheckCircle2, Save, Loader2, Eye, EyeOff, RotateCw } from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { getHealth, getAgentSettings, updateAgentSettings, type HealthData, type AgentSettings } from '../../lib/api';
import { useToast } from '../../hooks/useToast';

function formatUptime(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

const MAX_MEMORY_MB = 1024; // 1 GB ceiling for progress bar

function SandboxPlaceholder() {
  return (
    <div className="flex flex-col items-center justify-center py-8 text-zinc-500">
      <Server className="w-8 h-8 mb-3 text-zinc-600" />
      <p className="text-sm">沙盒监控即将推出</p>
      <p className="text-xs text-zinc-600 mt-1">技能执行时将实时显示沙盒状态</p>
    </div>
  );
}

export function Console() {
  const [activeNav, setActiveNav] = useState<'overview' | 'model'>('overview');
  const [health, setHealth] = useState<HealthData | null>(null);
  const [recentSessions, setRecentSessions] = useState<{ session_id: string; project_id: string; title: string; created_at: string }[]>([]);

  useEffect(() => {
    const poll = async () => {
      try {
        const data = await getHealth();
        setHealth(prev => {
          if (prev &&
              prev.cpu_percent === data.cpu_percent &&
              prev.memory_mb === data.memory_mb &&
              prev.uptime_seconds === data.uptime_seconds &&
              prev.status === data.status) return prev;
          return data;
        });
      } catch { /* silent */ }
    };
    poll();
    const id = setInterval(poll, 10_000);
    return () => clearInterval(id);
  }, []);

  // 审计事件暂不加载（会话已改为按项目绑定模式）

  const healthStatus = health ? (health.status === 'ok' ? '正常' : '异常') : '--';
  const uptimeValue = health ? formatUptime(health.uptime_seconds) : '--';
  const memoryValue = health ? `${health.memory_mb} MB` : '--';
  const cpuValue = health ? `${health.cpu_percent}%` : '--';

  return (
    <div className="flex-1 flex h-full bg-zinc-950 overflow-hidden">
      {/* Sidebar */}
      <div className="w-64 border-r border-zinc-800 bg-zinc-900/50 flex flex-col shrink-0">
        <div className="p-6 border-b border-zinc-800">
          <h2 className="text-lg font-bold text-zinc-100 flex items-center gap-2">
            <Terminal className="w-5 h-5 text-indigo-400" />
            系统控制台
          </h2>
        </div>
        <nav className="flex-1 p-4 space-y-2">
          <NavItem icon={Activity} label="概览" active={activeNav === 'overview'} onClick={() => setActiveNav('overview')} />
          <NavItem icon={Server} label="模型设置" active={activeNav === 'model'} onClick={() => setActiveNav('model')} />
          <NavItem icon={Network} label="LLM 路由" disabled />
          <NavItem icon={Shield} label="安全与审计" disabled />
        </nav>
        <div className="p-4 border-t border-zinc-800 text-xs text-zinc-400 font-mono text-center">
          {health ? `v${health.version}` : 'Enterprise v2.4.0'}
        </div>
      </div>

      {/* Main Content */}
      {activeNav === 'model' ? (
        <ModelSettings />
      ) : (
      <ScrollArea className="flex-1">
        <div className="max-w-6xl mx-auto space-y-8 pb-20 p-8">
          <div className="flex items-center justify-between">
            <h1 className="text-2xl font-bold text-zinc-100">系统概览</h1>
            <div className="flex items-center gap-2">
              <div className={`w-2 h-2 rounded-full ${health?.status === 'ok' ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-500'}`}></div>
              <span className={`text-sm font-medium ${health?.status === 'ok' ? 'text-emerald-400' : 'text-zinc-400'}`}>
                {health ? (health.status === 'ok' ? '所有系统运行正常' : '系统异常') : '连接中...'}
              </span>
            </div>
          </div>

          {/* KPI Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <KPICard title="健康状态" value={healthStatus} subtitle="Agent 运行状态" icon={Activity} color="emerald" />
            <KPICard title="运行时长" value={uptimeValue} subtitle="自上次启动" icon={Server} color="indigo" />
            <KPICard title="内存占用" value={memoryValue} subtitle="进程 RSS" icon={HardDrive} color="amber" />
            <KPICard title="CPU 使用率" value={cpuValue} subtitle="当前时刻" icon={Cpu} color="blue" />
          </div>

          {/* Resource Monitoring */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="p-6 rounded-xl border border-zinc-800 bg-zinc-900/50">
              <h3 className="text-lg font-semibold text-zinc-200 mb-6 flex items-center gap-2">
                <Cpu className="w-5 h-5 text-indigo-400" />
                计算集群负载
              </h3>
              <div className="space-y-6">
                <ResourceBar label="CPU 使用率" value={health?.cpu_percent ?? 0} color="bg-amber-500" />
                <ResourceBar label="内存 (RSS)" value={health ? Math.min(100, Math.round(health.memory_mb / MAX_MEMORY_MB * 100)) : 0} color="bg-indigo-500" />
              </div>
            </div>

            <div className="p-6 rounded-xl border border-zinc-800 bg-zinc-900/50">
              <h3 className="text-lg font-semibold text-zinc-200 mb-6 flex items-center gap-2">
                <HardDrive className="w-5 h-5 text-indigo-400" />
                Podman 沙盒矩阵
              </h3>
              <SandboxPlaceholder />
            </div>
          </div>

          {/* Audit Logs */}
          <div className="p-6 rounded-xl border border-zinc-800 bg-zinc-900/50">
            <h3 className="text-lg font-semibold text-zinc-200 mb-6 flex items-center gap-2">
              <Shield className="w-5 h-5 text-indigo-400" />
              近期审计事件
            </h3>
            {recentSessions.length === 0 ? (
              <p className="text-sm text-zinc-500">暂无会话记录</p>
            ) : (
              <div className="space-y-4">
                {recentSessions.map(s => (
                  <AuditRow
                    key={s.session_id}
                    time={s.created_at?.slice(11, 19) || '--:--:--'}
                    user={s.project_id}
                    action={s.title || '未命名会话'}
                    target={s.session_id.slice(0, 8)}
                    status="success"
                  />
                ))}
              </div>
            )}
          </div>
        </div>
      </ScrollArea>
      )}
    </div>
  );
}

// ── 模型设置 ──

function ModelSettings() {
  const [settings, setSettings] = useState<AgentSettings | null>(null);
  const [draft, setDraft] = useState<Partial<AgentSettings>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [showKey, setShowKey] = useState(false);
  const toast = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getAgentSettings();
      setSettings(data);
      setDraft({});
    } catch {
      toast.show('加载设置失败');
    } finally {
      setLoading(false);
    }
    // toast.show is stable (useCallback), safe to omit toast object
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => { load(); }, [load]);

  const val = (key: keyof AgentSettings) => (draft[key] ?? settings?.[key] ?? '') as string;
  const changed = (key: keyof AgentSettings, value: string) => setDraft(prev => ({ ...prev, [key]: value }));
  const hasChanges = Object.keys(draft).length > 0;

  const handleSave = async () => {
    if (!hasChanges) return;
    setSaving(true);
    try {
      const data = await updateAgentSettings(draft);
      setSettings(data);
      setDraft({});
      toast.show('设置已保存');
    } catch {
      toast.show('保存失败');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <Loader2 className="w-6 h-6 text-indigo-400 animate-spin" />
      </div>
    );
  }

  return (
    <ScrollArea className="flex-1">
      <div className="max-w-3xl mx-auto space-y-8 pb-20 p-8">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-zinc-100">模型设置</h1>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={load} className="text-zinc-400 hover:text-zinc-100">
              <RotateCw className="w-4 h-4 mr-1.5" /> 刷新
            </Button>
            <Button
              size="sm"
              disabled={!hasChanges || saving}
              onClick={handleSave}
              className="bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
            >
              {saving ? <Loader2 className="w-4 h-4 mr-1.5 animate-spin" /> : <Save className="w-4 h-4 mr-1.5" />}
              保存
            </Button>
          </div>
        </div>

        {/* LLM 配置 */}
        <SettingsSection title="LLM 配置" description="大语言模型的 API 连接设置">
          <SettingsField label="API Key" description="Anthropic API 密钥（如使用兼容代理可填代理密钥）">
            <div className="relative">
              <Input
                type={showKey ? 'text' : 'password'}
                value={val('anthropic_api_key')}
                onChange={(e) => changed('anthropic_api_key', e.target.value)}
                placeholder="sk-..."
                className="bg-zinc-900 border-zinc-700 pr-10"
              />
              <button
                type="button"
                onClick={() => setShowKey(!showKey)}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300"
              >
                {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </SettingsField>
          <SettingsField label="API Base URL" description="留空使用默认地址，填写代理地址可用于国内访问">
            <Input
              value={val('anthropic_base_url')}
              onChange={(e) => changed('anthropic_base_url', e.target.value)}
              placeholder="留空使用默认地址"
              className="bg-zinc-900 border-zinc-700"
            />
          </SettingsField>
          <SettingsField label="默认模型" description="对话使用的模型名称">
            <Input
              value={val('default_model')}
              onChange={(e) => changed('default_model', e.target.value)}
              placeholder="留空使用默认模型"
              className="bg-zinc-900 border-zinc-700"
            />
          </SettingsField>
          <SettingsField label="最大轮次" description="单次对话 Agent 最大调用轮次">
            <Input
              type="number"
              value={val('sdk_max_turns')}
              onChange={(e) => changed('sdk_max_turns', e.target.value)}
              className="bg-zinc-900 border-zinc-700 w-32"
            />
          </SettingsField>
        </SettingsSection>

        {/* [云端已禁用] 原"云端连接" section 整体注释 —— 服务器地址字段写空也没人用；
            本地端口字段移到下面 SDK 设置里。
        <SettingsSection title="云端连接" description="连接到海尔搜索基金云端服务器">
          <SettingsField label="服务器地址" description="云端 API 服务器的完整 URL">
            <Input
              value={val('server_url')}
              onChange={(e) => changed('server_url', e.target.value)}
              placeholder="https://api.example.com"
              className="bg-zinc-900 border-zinc-700"
            />
          </SettingsField>
          <SettingsField label="本地端口" description="Agent 本地服务端口（修改后需重启）">
            <Input
              value={String(settings?.port ?? '')}
              disabled
              className="bg-zinc-800 border-zinc-700 w-32 text-zinc-500"
            />
            <p className="text-xs text-zinc-600 mt-1">端口修改需要通过环境变量 HAIER_PORT 设置并重启</p>
          </SettingsField>
        </SettingsSection>
        */}

        {/* 本地服务 */}
        <SettingsSection title="本地服务" description="Agent 本地服务信息">
          <SettingsField label="本地端口" description="Agent 本地服务端口（修改后需重启）">
            <Input
              value={String(settings?.port ?? '')}
              disabled
              className="bg-zinc-800 border-zinc-700 w-32 text-zinc-500"
            />
            <p className="text-xs text-zinc-600 mt-1">端口修改需要通过环境变量 HAIER_PORT 设置并重启</p>
          </SettingsField>
        </SettingsSection>

        {/* 知识库 */}
        <SettingsSection title="知识库" description="文件解析和向量索引参数">
          <div className="grid grid-cols-3 gap-4">
            <SettingsField label="分块大小" description="token 数">
              <Input
                type="number"
                value={val('chunk_size')}
                onChange={(e) => changed('chunk_size', e.target.value)}
                className="bg-zinc-900 border-zinc-700"
              />
            </SettingsField>
            <SettingsField label="分块重叠" description="token 数">
              <Input
                type="number"
                value={val('chunk_overlap')}
                onChange={(e) => changed('chunk_overlap', e.target.value)}
                className="bg-zinc-900 border-zinc-700"
              />
            </SettingsField>
            <SettingsField label="文件大小上限" description="MB">
              <Input
                type="number"
                value={val('max_file_size_mb')}
                onChange={(e) => changed('max_file_size_mb', e.target.value)}
                className="bg-zinc-900 border-zinc-700"
              />
            </SettingsField>
          </div>
        </SettingsSection>
      </div>
    </ScrollArea>
  );
}

function SettingsSection({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 overflow-hidden">
      <div className="px-6 py-4 border-b border-zinc-800">
        <h2 className="text-lg font-semibold text-zinc-100">{title}</h2>
        <p className="text-sm text-zinc-500 mt-0.5">{description}</p>
      </div>
      <div className="p-6 space-y-5">{children}</div>
    </div>
  );
}

function SettingsField({ label, description, children }: { label: string; description?: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="block text-sm font-medium text-zinc-300 mb-1.5">{label}</label>
      {description && <p className="text-xs text-zinc-500 mb-2">{description}</p>}
      {children}
    </div>
  );
}

function NavItem({ icon: Icon, label, active, disabled, onClick }: { icon: any, label: string, active?: boolean, disabled?: boolean, onClick?: () => void }) {
  return (
    <button
      disabled={disabled}
      onClick={onClick}
      className={`w-full flex items-center gap-3 px-4 py-2.5 rounded-lg transition-colors text-sm font-medium ${
        active ? 'bg-indigo-600/20 text-indigo-400'
          : disabled ? 'text-zinc-600 cursor-not-allowed'
          : 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100'
      }`}
    >
      <Icon className="w-4 h-4" />
      {label}
      {disabled && <span className="ml-auto text-[10px] text-zinc-600">即将推出</span>}
    </button>
  );
}

function KPICard({ title, value, subtitle, icon: Icon, color }: { title: string, value: string, subtitle: string, icon: any, color: 'emerald' | 'indigo' | 'amber' | 'blue' }) {
  const colors = {
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
    indigo: 'text-indigo-400 bg-indigo-500/10 border-indigo-500/20',
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
    blue: 'text-blue-400 bg-blue-500/10 border-blue-500/20',
  };

  return (
    <div className="p-6 rounded-xl border border-zinc-800 bg-zinc-900/50 flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-medium text-zinc-400">{title}</h3>
        <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${colors[color]}`}>
          <Icon className="w-4 h-4" />
        </div>
      </div>
      <div className="text-3xl font-bold text-zinc-100 mb-2">{value}</div>
      <div className="text-xs font-medium text-zinc-500">
        {subtitle}
      </div>
    </div>
  );
}

function ResourceBar({ label, value, color }: { label: string, value: number, color: string }) {
  return (
    <div>
      <div className="flex justify-between mb-2 text-sm">
        <span className="text-zinc-300">{label}</span>
        <span className="text-zinc-400 font-mono">{value}%</span>
      </div>
      <div className="h-2 bg-zinc-800 rounded-full overflow-hidden">
        <div className={`h-full ${color} transition-all duration-1000 ease-out`} style={{ width: `${value}%` }}></div>
      </div>
    </div>
  );
}

function AuditRow({ time, user, action, target, status }: { time: string, user: string, action: string, target: string, status: 'success' | 'warning' | 'error' }) {
  return (
    <div className="flex items-center justify-between p-3 rounded-lg border border-zinc-800 bg-zinc-950/50 hover:bg-zinc-800 transition-colors">
      <div className="flex items-center gap-4">
        <div className="w-20 text-xs font-mono text-zinc-400">{time}</div>
        <div className="w-48 text-sm text-zinc-300 truncate">{user}</div>
        <div className="text-sm font-medium text-zinc-200">{action}</div>
        <div className="text-sm text-zinc-400 hidden lg:block">- {target}</div>
      </div>
      <div>
        {status === 'success' && <CheckCircle2 className="w-4 h-4 text-emerald-500" />}
        {status === 'warning' && <AlertTriangle className="w-4 h-4 text-amber-500" />}
        {status === 'error' && <AlertTriangle className="w-4 h-4 text-red-500" />}
      </div>
    </div>
  );
}
