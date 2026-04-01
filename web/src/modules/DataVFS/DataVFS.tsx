import { Database, Network } from 'lucide-react';

export function DataVFS() {
  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 overflow-hidden">
      {/* Header */}
      <div className="h-16 border-b border-zinc-800 flex items-center justify-between px-8 shrink-0 bg-zinc-900/50">
        <h1 className="text-xl font-semibold text-zinc-100 flex items-center gap-2">
          <Database className="w-5 h-5 text-indigo-400" />
          数据与 VFS
        </h1>
      </div>

      {/* MCP 连接器 */}
      <div className="flex-1 overflow-hidden flex flex-col p-8">
        <div className="max-w-4xl mx-auto w-full">
          <h2 className="text-2xl font-bold text-zinc-100 mb-2">企业连接器 (MCP)</h2>
          <p className="text-zinc-400 mb-8">管理外部系统的 OAuth SSO 授权。这些授权允许您的智能体代表您安全地访问企业数据。</p>

          <div className="flex flex-col items-center justify-center py-16 text-zinc-500">
            <Network className="w-12 h-12 mb-4 text-zinc-600" />
            <p className="text-lg font-medium text-zinc-300 mb-2">即将推出</p>
            <p className="text-sm text-zinc-500 text-center max-w-md">
              MCP 连接器管理功能正在开发中。届时您可以在此配置 ERP、CRM 等企业系统的 OAuth 授权。
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
