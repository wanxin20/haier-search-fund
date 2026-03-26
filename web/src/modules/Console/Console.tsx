import { useMemo, useState, useEffect } from 'react';
import { Terminal, Activity, Server, Shield, Cpu, HardDrive, Network, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { getHealth, type HealthData } from '../../lib/api';

function formatUptime(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

function SandboxGrid() {
  const cells = useMemo(() =>
    Array.from({ length: 64 }, () => {
      const status = Math.random();
      let color = 'bg-emerald-500/20 border-emerald-500/50';
      if (status > 0.8) color = 'bg-amber-500/20 border-amber-500/50';
      if (status > 0.95) color = 'bg-red-500/20 border-red-500/50 animate-pulse';
      if (status < 0.1) color = 'bg-zinc-800 border-zinc-700';
      return color;
    }), []);

  return (
    <div className="grid grid-cols-8 gap-2 mb-4">
      {cells.map((color, i) => (
        <div key={i} className={`aspect-square rounded border ${color} transition-colors`} title={`Sandbox #${i}`} />
      ))}
    </div>
  );
}

export function Console() {
  const [health, setHealth] = useState<HealthData | null>(null);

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
          <NavItem icon={Activity} label="概览" active />
          <NavItem icon={Server} label="模型设置" />
          <NavItem icon={Network} label="LLM 路由" />
          <NavItem icon={Shield} label="安全与审计" />
        </nav>
        <div className="p-4 border-t border-zinc-800 text-xs text-zinc-400 font-mono text-center">
          {health ? `v${health.version}` : 'Enterprise v2.4.0'}
        </div>
      </div>

      {/* Main Content */}
      <ScrollArea className="flex-1 p-8">
        <div className="max-w-6xl mx-auto space-y-8 pb-20">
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
                <ResourceBar label="CPU 使用率" value={health?.cpu_percent ?? 0} color="bg-amber-500" live={!!health} />
                <ResourceBar label="内存 (RAM)" value={78} color="bg-indigo-500" live={false} />
                <ResourceBar label="GPU VRAM" value={92} color="bg-red-500" live={false} />
                <ResourceBar label="存储 I/O" value={45} color="bg-emerald-500" live={false} />
              </div>
            </div>

            <div className="p-6 rounded-xl border border-zinc-800 bg-zinc-900/50">
              <h3 className="text-lg font-semibold text-zinc-200 mb-6 flex items-center gap-2">
                <HardDrive className="w-5 h-5 text-indigo-400" />
                Podman 沙盒矩阵
              </h3>
              <SandboxGrid />
              <div className="flex items-center justify-between text-xs text-zinc-400 mt-4">
                <div className="flex items-center gap-4">
                  <span className="flex items-center gap-1"><div className="w-2 h-2 rounded bg-emerald-500/50"></div> 健康</span>
                  <span className="flex items-center gap-1"><div className="w-2 h-2 rounded bg-amber-500/50"></div> 高负载</span>
                  <span className="flex items-center gap-1"><div className="w-2 h-2 rounded bg-red-500/50"></div> 超时</span>
                </div>
                <Button variant="outline" size="sm" className="h-7 text-xs border-zinc-700 text-zinc-300 hover:bg-zinc-800">
                  清理僵尸进程
                </Button>
              </div>
            </div>
          </div>

          {/* Audit Logs */}
          <div className="p-6 rounded-xl border border-zinc-800 bg-zinc-900/50">
            <h3 className="text-lg font-semibold text-zinc-200 mb-6 flex items-center gap-2">
              <Shield className="w-5 h-5 text-indigo-400" />
              近期审计事件
            </h3>
            <div className="space-y-4">
              <AuditRow
                time="10:42:05"
                user="admin@company.com"
                action="更新全局模型路由"
                target="Gemini 3.1 Pro -> 默认"
                status="success"
              />
              <AuditRow
                time="10:15:22"
                user="system"
                action="自动扩展沙盒集群"
                target="节点: 12 -> 16"
                status="success"
              />
              <AuditRow
                time="09:58:11"
                user="j.doe@company.com"
                action="HITL 审批被拒绝"
                target="操作: 发送邮件 (市场部)"
                status="warning"
              />
              <AuditRow
                time="09:12:45"
                user="system"
                action="MCP 连接器授权失败"
                target="Workday HR (Token 已过期)"
                status="error"
              />
            </div>
          </div>
        </div>
      </ScrollArea>
    </div>
  );
}

function NavItem({ icon: Icon, label, active }: { icon: any, label: string, active?: boolean }) {
  return (
    <button className={`w-full flex items-center gap-3 px-4 py-2.5 rounded-lg transition-colors text-sm font-medium ${
      active ? 'bg-indigo-600/20 text-indigo-400' : 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100'
    }`}>
      <Icon className="w-4 h-4" />
      {label}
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

function ResourceBar({ label, value, color, live }: { label: string, value: number, color: string, live?: boolean }) {
  return (
    <div>
      <div className="flex justify-between mb-2 text-sm">
        <span className="text-zinc-300 flex items-center gap-1">
          {label}
          {live === false && <span className="text-xs text-zinc-600 font-normal">(模拟)</span>}
        </span>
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
