import { useState, useEffect } from 'react';
import { Database, BrainCircuit, BookOpen, Link, Search, AlertCircle, Trash2, Plus, X } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { getMemory, putMemory, deleteMemory, type MemoryItem } from '../../lib/api';

export function DataVFS() {
  // ── Cortex state ──
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [memLoading, setMemLoading] = useState(true);
  const [cortexSearch, setCortexSearch] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);

  // ── Wiki state ──
  const [wikiEntries, setWikiEntries] = useState<MemoryItem[]>([]);
  const [wikiLoading, setWikiLoading] = useState(true);
  const [wikiSearch, setWikiSearch] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [newKey, setNewKey] = useState('');
  const [newValue, setNewValue] = useState('');
  const [saving, setSaving] = useState(false);

  function loadMemories() {
    setMemLoading(true);
    getMemory()
      .then(data => setMemories(data.filter(m => m.category !== 'wiki')))
      .catch(() => setMemories([]))
      .finally(() => setMemLoading(false));
  }

  function loadWiki() {
    setWikiLoading(true);
    getMemory('wiki')
      .then(data => setWikiEntries(data))
      .catch(() => setWikiEntries([]))
      .finally(() => setWikiLoading(false));
  }

  useEffect(() => {
    loadMemories();
    loadWiki();
  }, []);

  const filteredMemories = memories.filter(
    m =>
      m.key.toLowerCase().includes(cortexSearch.toLowerCase()) ||
      m.value.toLowerCase().includes(cortexSearch.toLowerCase()),
  );

  const filteredWiki = wikiEntries.filter(
    m =>
      m.key.toLowerCase().includes(wikiSearch.toLowerCase()) ||
      m.value.toLowerCase().includes(wikiSearch.toLowerCase()),
  );

  async function handleCreateWiki() {
    if (!newKey.trim() || !newValue.trim()) return;
    setSaving(true);
    try {
      await putMemory(newKey.trim(), newValue.trim(), 'wiki');
      setNewKey('');
      setNewValue('');
      setShowCreate(false);
      loadWiki();
    } catch {
      setActionError('创建失败，请重试');
    } finally {
      setSaving(false);
    }
  }

  async function handleDeleteMemory(key: string) {
    try {
      await deleteMemory(key);
      loadMemories();
    } catch {
      setActionError('删除失败');
    }
  }

  // Auto-clear action errors
  useEffect(() => {
    if (!actionError) return;
    const t = setTimeout(() => setActionError(null), 3000);
    return () => clearTimeout(t);
  }, [actionError]);

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 overflow-hidden">
      {actionError && (
        <div className="px-4 py-2 bg-red-500/10 border-b border-red-500/20 text-red-400 text-xs flex items-center gap-2">
          <AlertCircle className="w-3.5 h-3.5 shrink-0" />
          {actionError}
        </div>
      )}
      {/* Header */}
      <div className="h-16 border-b border-zinc-800 flex items-center justify-between px-8 shrink-0 bg-zinc-900/50">
        <h1 className="text-xl font-semibold text-zinc-100 flex items-center gap-2">
          <Database className="w-5 h-5 text-indigo-400" />
          数据与 VFS
        </h1>
      </div>

      <Tabs defaultValue="cortex" className="flex-1 flex flex-col overflow-hidden">
        <div className="px-8 pt-6 shrink-0">
          <TabsList className="grid w-full max-w-md grid-cols-3 bg-zinc-900 border border-zinc-800">
            <TabsTrigger value="cortex" className="text-zinc-400 hover:text-white transition-colors">个人记忆</TabsTrigger>
            <TabsTrigger value="wiki" className="text-zinc-400 hover:text-white transition-colors">Wiki 与知识库</TabsTrigger>
            <TabsTrigger value="mcp" className="text-zinc-400 hover:text-white transition-colors">MCP 连接器</TabsTrigger>
          </TabsList>
        </div>

        {/* ── Cortex Tab ── */}
        <TabsContent value="cortex" className="flex-1 overflow-hidden flex flex-col mt-0 p-8">
          <div className="flex-1 rounded-xl border border-zinc-800 bg-zinc-900/30 flex flex-col overflow-hidden">
            <div className="p-4 border-b border-zinc-800 flex items-center justify-between bg-zinc-900/50">
              <div className="flex items-center gap-2">
                <BrainCircuit className="w-5 h-5 text-indigo-400" />
                <h2 className="font-semibold text-zinc-200">记忆图谱</h2>
              </div>
              <div className="flex items-center gap-3">
                <div className="relative">
                  <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-zinc-400" />
                  <Input
                    placeholder="搜索记忆..."
                    value={cortexSearch}
                    onChange={e => setCortexSearch(e.target.value)}
                    className="pl-9 bg-zinc-950 border-zinc-800 h-9 w-48"
                  />
                </div>
                {!memLoading && (
                  <Badge variant="outline" className="bg-zinc-950 border-zinc-800 text-zinc-400">
                    {filteredMemories.length} 个节点
                  </Badge>
                )}
              </div>
            </div>

            <ScrollArea className="flex-1">
              {memLoading ? (
                <div className="flex items-center justify-center h-48 text-zinc-500 text-sm">加载中…</div>
              ) : filteredMemories.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-48 gap-3">
                  <BrainCircuit className="w-10 h-10 text-zinc-700" />
                  <p className="text-zinc-500 text-sm">
                    {cortexSearch ? '未找到匹配的记忆' : '暂无记忆条目'}
                  </p>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 p-4">
                  {filteredMemories.map(m => (
                    <div
                      key={m.key}
                      className="p-3 rounded-lg bg-zinc-900 border border-zinc-800 hover:border-zinc-700 transition-colors group"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="text-indigo-400 font-medium text-sm break-all">{m.key}</span>
                        <button
                          onClick={() => handleDeleteMemory(m.key)}
                          className="shrink-0 opacity-0 group-hover:opacity-100 transition-opacity text-zinc-600 hover:text-red-400"
                          title="遗忘记忆"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <p className="text-zinc-400 text-sm mt-1 line-clamp-3">{m.value}</p>
                      <span className="text-xs text-zinc-600 mt-2 block">{m.category}</span>
                    </div>
                  ))}
                </div>
              )}
            </ScrollArea>
          </div>
        </TabsContent>

        {/* ── Wiki Tab ── */}
        <TabsContent value="wiki" className="flex-1 overflow-hidden flex flex-col mt-0 p-8">
          <div className="flex items-center justify-between mb-6">
            <div className="relative w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-zinc-400" />
              <Input
                placeholder="搜索知识库..."
                value={wikiSearch}
                onChange={e => setWikiSearch(e.target.value)}
                className="pl-9 bg-zinc-900 border-zinc-800 h-9"
              />
            </div>
            <Button
              className="bg-indigo-600 hover:bg-indigo-700 text-white h-9"
              onClick={() => setShowCreate(true)}
            >
              <Plus className="w-4 h-4 mr-1" />
              创建条目
            </Button>
          </div>

          {/* Create Dialog */}
          {showCreate && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
              <div className="bg-zinc-900 border border-zinc-700 rounded-xl p-6 w-full max-w-md shadow-2xl">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-zinc-100">新建 Wiki 条目</h3>
                  <button onClick={() => setShowCreate(false)} className="text-zinc-400 hover:text-white">
                    <X className="w-5 h-5" />
                  </button>
                </div>
                <div className="space-y-4">
                  <div>
                    <label className="text-xs text-zinc-400 mb-1 block">标题 / Key</label>
                    <Input
                      placeholder="例如：2026 审计指南"
                      value={newKey}
                      onChange={e => setNewKey(e.target.value)}
                      className="bg-zinc-950 border-zinc-700"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-zinc-400 mb-1 block">内容</label>
                    <textarea
                      placeholder="条目内容..."
                      value={newValue}
                      onChange={e => setNewValue(e.target.value)}
                      rows={4}
                      className="w-full rounded-md border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 placeholder-zinc-500 resize-none focus:outline-none focus:ring-1 focus:ring-indigo-500"
                    />
                  </div>
                </div>
                <div className="flex justify-end gap-3 mt-6">
                  <Button variant="outline" className="border-zinc-700 text-zinc-300" onClick={() => setShowCreate(false)}>
                    取消
                  </Button>
                  <Button
                    className="bg-indigo-600 hover:bg-indigo-700 text-white"
                    onClick={handleCreateWiki}
                    disabled={saving || !newKey.trim() || !newValue.trim()}
                  >
                    {saving ? '保存中…' : '保存'}
                  </Button>
                </div>
              </div>
            </div>
          )}

          <ScrollArea className="flex-1">
            {wikiLoading ? (
              <div className="flex items-center justify-center h-48 text-zinc-500 text-sm">加载中…</div>
            ) : filteredWiki.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-48 gap-3">
                <BookOpen className="w-10 h-10 text-zinc-700" />
                <p className="text-zinc-500 text-sm">
                  {wikiSearch ? '未找到匹配的条目' : '暂无 Wiki 条目，点击「创建条目」开始'}
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 pb-20">
                {filteredWiki.map(m => (
                  <div key={m.key} className="p-5 rounded-xl border border-zinc-800 bg-zinc-900/50 hover:bg-zinc-900 transition-colors cursor-pointer">
                    <div className="flex items-center gap-3 mb-3">
                      <div className="w-8 h-8 rounded bg-indigo-500/10 flex items-center justify-center">
                        <BookOpen className="w-4 h-4 text-indigo-400" />
                      </div>
                      <h3 className="font-medium text-zinc-200 truncate">{m.key}</h3>
                    </div>
                    <p className="text-sm text-zinc-400 line-clamp-2 mb-4">{m.value}</p>
                    <div className="flex items-center justify-between text-xs text-zinc-400">
                      <span>&nbsp;</span>
                      <Badge variant="outline" className="bg-zinc-950 border-zinc-800">{m.category}</Badge>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </ScrollArea>
        </TabsContent>

        {/* ── MCP Tab (unchanged) ── */}
        <TabsContent value="mcp" className="flex-1 overflow-hidden flex flex-col mt-0 p-8">
          <div className="max-w-4xl mx-auto w-full">
            <h2 className="text-2xl font-bold text-zinc-100 mb-2">企业连接器 (MCP)</h2>
            <p className="text-zinc-400 mb-8">管理外部系统的 OAuth SSO 授权。这些授权允许您的智能体代表您安全地访问企业数据。</p>

            <div className="space-y-4">
              <ConnectorCard
                name="企业 ERP"
                desc="SAP S/4HANA - 读取财务分类账和库存的权限。"
                status="connected"
                lastSync="10 分钟前"
              />
              <ConnectorCard
                name="Jira Cloud"
                desc="Atlassian - 对项目问题和冲刺的读/写权限。"
                status="connected"
                lastSync="1 小时前"
              />
              <ConnectorCard
                name="Salesforce CRM"
                desc="客户数据、潜在客户和机会管道。"
                status="unauthorized"
              />
              <ConnectorCard
                name="Workday HR"
                desc="员工目录、组织结构图和休假余额。"
                status="error"
                errorMsg="Token 已过期。请重新授权。"
              />
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}

function ConnectorCard({ name, desc, status, lastSync, errorMsg }: { name: string, desc: string, status: 'connected' | 'unauthorized' | 'error', lastSync?: string, errorMsg?: string }) {
  return (
    <div className="p-5 rounded-xl border border-zinc-800 bg-zinc-900/50 flex items-center justify-between">
      <div className="flex items-start gap-4">
        <div className={`w-12 h-12 rounded-lg flex items-center justify-center shrink-0 ${
          status === 'connected' ? 'bg-emerald-500/10 border border-emerald-500/20' :
          status === 'error' ? 'bg-red-500/10 border border-red-500/20' :
          'bg-zinc-800 border border-zinc-700'
        }`}>
          <Link className={`w-6 h-6 ${
            status === 'connected' ? 'text-emerald-400' :
            status === 'error' ? 'text-red-400' :
            'text-zinc-400'
          }`} />
        </div>
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h3 className="text-lg font-semibold text-zinc-100">{name}</h3>
            {status === 'connected' && <Badge className="bg-emerald-500/20 text-emerald-400 border-emerald-500/30 hover:bg-emerald-500/20">已连接</Badge>}
            {status === 'unauthorized' && <Badge variant="outline" className="text-zinc-400 border-zinc-700 bg-zinc-900">未授权</Badge>}
            {status === 'error' && <Badge variant="destructive" className="bg-red-500/20 text-red-400 border-red-500/30 hover:bg-red-500/20">错误</Badge>}
          </div>
          <p className="text-sm text-zinc-400 mb-2">{desc}</p>
          {status === 'connected' && <p className="text-xs text-zinc-400">上次同步：{lastSync}</p>}
          {status === 'error' && <p className="text-xs text-red-400 flex items-center gap-1"><AlertCircle className="w-3 h-3" /> {errorMsg}</p>}
        </div>
      </div>
      <div>
        {status === 'connected' ? (
          <Button variant="outline" className="border-zinc-700 text-zinc-300 hover:bg-zinc-800 hover:text-white">
            管理
          </Button>
        ) : (
          <Button className="bg-indigo-600 hover:bg-indigo-700 text-white">
            OAuth SSO 登录
          </Button>
        )}
      </div>
    </div>
  );
}
