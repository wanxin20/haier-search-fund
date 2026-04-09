import { useState, useEffect, useCallback } from 'react';
import {
  Plug, Globe, Terminal, RotateCw, Loader2, Eye, EyeOff,
  Download, CheckCircle2, Trash2,
} from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import {
  getEnabledMcpServices, getEnabledMcpServiceList,
  getLocalMcpConfig, installMcpConfig, removeLocalMcpConfig,
  type McpServiceItem, type McpLocalStatus,
} from '../../lib/services/cloud-mcp';
import { useConfirm } from '../../components/ConfirmDialog';
import { useToast } from '../../hooks/useToast';

export function McpServices() {
  const [services, setServices] = useState<McpServiceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [localStatus, setLocalStatus] = useState<McpLocalStatus | null>(null);
  const [installing, setInstalling] = useState(false);
  const confirm = useConfirm();
  const toast = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [list, local] = await Promise.all([
        getEnabledMcpServiceList(),
        getLocalMcpConfig().catch(() => null),
      ]);
      setServices(list);
      setLocalStatus(local);
    } catch (e: any) {
      setLoadError(e?.message ?? '未知错误');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const localServers = localStatus?.servers ?? {};
  const localInSync = localStatus?.installed
    && localStatus.server_count === services.length
    && services.every(s => Object.hasOwn(localServers, s.slug));

  const handleInstall = async () => {
    setInstalling(true);
    try {
      const config = await getEnabledMcpServices();
      const result = await installMcpConfig(config);
      setLocalStatus(result);
      toast.show(`已安装 ${result.server_count} 个 MCP 服务到本地`);
    } catch (e: any) {
      toast.show(`安装失败: ${e?.message ?? '未知错误'}`);
    } finally {
      setInstalling(false);
    }
  };

  const handleRemove = async () => {
    const ok = await confirm({
      title: '移除本地 MCP 配置',
      description: '移除后 Agent 对话将不再使用 MCP 工具，可随时重新安装。',
      confirmLabel: '移除',
      variant: 'destructive',
    });
    if (!ok) return;
    try {
      await removeLocalMcpConfig();
      setLocalStatus({ installed: false, path: '', server_count: 0, servers: {} });
      toast.show('已移除本地 MCP 配置');
    } catch {
      toast.show('移除失败');
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full bg-white overflow-hidden">
      {/* Header */}
      <div className="h-14 border-b border-gray-200 flex items-center justify-between px-8 shrink-0">
        <div className="flex items-center gap-3">
          <Plug className="w-5 h-5 text-indigo-500" />
          <h1 className="text-lg font-semibold text-gray-900">MCP 服务</h1>
          <Badge variant="secondary" className="text-xs bg-gray-100 text-gray-500 border-gray-200">
            {services.length} 个可用
          </Badge>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={load} className="text-gray-400 hover:text-gray-900">
            <RotateCw className="w-4 h-4" />
          </Button>
          {services.length > 0 && (
            localInSync ? (
              <Button variant="ghost" size="sm" disabled className="text-emerald-600 h-9 gap-1.5">
                <CheckCircle2 className="w-4 h-4" /> 已安装
              </Button>
            ) : (
              <Button
                size="sm"
                onClick={handleInstall}
                disabled={installing}
                className="bg-indigo-600 hover:bg-indigo-700 text-white h-9 gap-1.5"
              >
                {installing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
                {localStatus?.installed ? '更新到本地' : '安装到本地'}
              </Button>
            )
          )}
          {localStatus?.installed && (
            <Button variant="ghost" size="sm" onClick={handleRemove} className="text-gray-400 hover:text-red-500 h-9 w-9 p-0" title="移除本地配置">
              <Trash2 className="w-4 h-4" />
            </Button>
          )}
        </div>
      </div>

      {/* Local status bar */}
      {!loading && localStatus && (
        <div className={`px-8 py-2 text-xs border-b flex items-center gap-2 ${
          localStatus.installed
            ? localInSync
              ? 'border-emerald-200 bg-emerald-50 text-emerald-600'
              : 'border-amber-200 bg-amber-50 text-amber-600'
            : 'border-gray-200 bg-gray-50 text-gray-500'
        }`}>
          <div className={`w-1.5 h-1.5 rounded-full ${
            localStatus.installed ? (localInSync ? 'bg-emerald-500' : 'bg-amber-500') : 'bg-gray-400'
          }`} />
          {localStatus.installed
            ? localInSync
              ? `本地已安装 ${localStatus.server_count} 个服务 · Agent 对话时自动使用`
              : `本地配置已过期 · 云端有 ${services.length} 个，本地有 ${localStatus.server_count} 个 · 请点击更新`
            : '未安装到本地 · Agent 对话时无法使用 MCP 工具'}
          {localStatus.path && (
            <span className="ml-auto font-mono text-gray-400 hidden sm:inline">{localStatus.path}</span>
          )}
        </div>
      )}

      {/* Content */}
      <ScrollArea className="flex-1">
        <div className="max-w-5xl mx-auto p-8 space-y-3">
          {loading ? (
            <div className="flex items-center justify-center py-20">
              <Loader2 className="w-6 h-6 text-indigo-500 animate-spin" />
            </div>
          ) : loadError ? (
            <div className="flex flex-col items-center justify-center py-20 text-gray-500">
              <Plug className="w-10 h-10 mb-3 text-red-300" />
              <p className="text-sm text-red-500">加载失败</p>
              <p className="text-xs text-gray-400 mt-1 font-mono">{loadError}</p>
              <Button variant="ghost" size="sm" onClick={load} className="mt-3 text-indigo-500">
                <RotateCw className="w-4 h-4 mr-1" /> 重试
              </Button>
            </div>
          ) : services.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-20 text-gray-500">
              <Plug className="w-10 h-10 mb-3 text-gray-300" />
              <p className="text-sm">暂无已启用的 MCP 服务</p>
              <p className="text-xs text-gray-400 mt-1">请在管理后台添加并启用 MCP 服务</p>
            </div>
          ) : (
            services.map(svc => (
              <ServiceCard key={svc.slug} svc={svc} installed={Object.hasOwn(localServers, svc.slug)} />
            ))
          )}
        </div>
      </ScrollArea>

      {toast.message && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-[100] px-4 py-2 rounded-lg bg-white border border-gray-200 text-sm text-gray-800 shadow-lg">
          {toast.message}
        </div>
      )}
    </div>
  );
}

function ServiceCard({ svc, installed }: { svc: McpServiceItem; installed: boolean }) {
  const [showHeaders, setShowHeaders] = useState(false);
  const TypeIcon = svc.type === 'sse' ? Globe : Terminal;

  const hasSecret = svc.type === 'sse'
    ? svc.headers && Object.keys(svc.headers).length > 0
    : svc.env && Object.keys(svc.env).length > 0;

  const secretLabel = svc.type === 'sse' ? 'Headers' : 'Env';
  const secretData = svc.type === 'sse' ? svc.headers : svc.env;

  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
      <div className="flex items-center gap-4 px-5 py-4">
        <div className="w-9 h-9 rounded-lg flex items-center justify-center shrink-0 bg-indigo-50 text-indigo-500">
          <TypeIcon className="w-4 h-4" />
        </div>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-medium text-gray-900 font-mono">{svc.slug}</span>
            <Badge variant="secondary" className="text-[10px] border-gray-200 text-gray-500 bg-gray-100">
              {svc.type.toUpperCase()}
            </Badge>
            {installed && (
              <Badge variant="secondary" className="text-[10px] border-emerald-200 text-emerald-600 bg-emerald-50">
                已安装
              </Badge>
            )}
          </div>
          <p className="text-xs text-gray-400 mt-0.5 truncate font-mono">
            {svc.type === 'sse' ? svc.url : `${svc.command} ${svc.args.join(' ')}`}
          </p>
        </div>

        {hasSecret && (
          <button
            onClick={() => setShowHeaders(prev => !prev)}
            className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-700 transition-colors px-2 py-1 rounded-md hover:bg-gray-100"
          >
            {showHeaders ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
            <span>{secretLabel}</span>
          </button>
        )}
      </div>

      {showHeaders && secretData && (
        <div className="border-t border-gray-200 px-5 py-3 bg-gray-50">
          <div className="space-y-1.5">
            {Object.entries(secretData).map(([k, v]) => (
              <div key={k} className="flex items-center gap-2 text-xs">
                <span className="text-gray-500 font-mono shrink-0">{k}:</span>
                <span className="text-gray-400 font-mono truncate">
                  {k.toLowerCase().includes('auth') || k.toLowerCase().includes('key') || k.toLowerCase().includes('secret')
                    ? `${String(v).slice(0, 8)}${'*'.repeat(16)}`
                    : String(v)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
