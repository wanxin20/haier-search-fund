import React, { useState, useEffect, useRef, useCallback } from 'react';
import { FileText, Folder, FolderOpen, Search, Database, BrainCircuit, BookOpen, RefreshCw, AlertCircle, Upload, Trash2, Zap, Loader2, Plus, Paperclip, Pencil, Plug, ChevronRight, ChevronDown } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { getFiles, getMemory, putMemory, deleteMemory, uploadFileWithProgress, indexFile, deleteFile, parseFile, type FileInfo, type MemoryItem } from '../../lib/api';
import { useToast } from '../../hooks/useToast';
import { useConfirm } from '../../components/ConfirmDialog';
import type { InjectedFile } from './Workspace';

interface LeftPaneProps {
  onInjectFile: (file: InjectedFile) => void;
}

export function LeftPane({ onInjectFile }: LeftPaneProps) {
  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden">
      <div className="p-4 border-b border-zinc-800 shrink-0">
        <h2 className="text-lg font-semibold text-zinc-100 flex items-center gap-2">
          <Database className="w-5 h-5 text-indigo-400" />
          上下文与数据
        </h2>
      </div>

      <Tabs defaultValue="files" className="flex-1 flex flex-col overflow-hidden">
        <div className="px-4 pt-4 shrink-0">
          <TabsList className="w-full grid grid-cols-3 bg-zinc-900 border border-zinc-800">
            <TabsTrigger value="files" className="text-xs text-zinc-400 hover:text-white transition-colors">文件</TabsTrigger>
            <TabsTrigger value="mcp" className="text-xs text-zinc-400 hover:text-white transition-colors">MCP</TabsTrigger>
            <TabsTrigger value="context" className="text-xs text-zinc-400 hover:text-white transition-colors">记忆</TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="files" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <FilesTab onInjectFile={onInjectFile} />
        </TabsContent>

        <TabsContent value="mcp" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <div className="flex-1 flex flex-col items-center justify-center text-center px-4">
            <div className="w-12 h-12 rounded-full bg-zinc-800 flex items-center justify-center mb-4">
              <Plug className="w-6 h-6 text-zinc-500" />
            </div>
            <p className="text-sm font-medium text-zinc-300">MCP 连接器管理即将推出</p>
            <p className="text-xs text-zinc-500 mt-1">管理企业系统 OAuth SSO 授权（ERP、CRM 等）</p>
          </div>
        </TabsContent>

        <TabsContent value="context" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <MemoryTab />
        </TabsContent>
      </Tabs>
    </div>
  );
}

// ── Files Tab (Tree View) ──

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes}B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)}K`;
  return `${(bytes / 1048576).toFixed(1)}M`;
}

// 可索引到知识库的文件类型（服务端 haier_agent/rag/parsers/ 为准，保持同步）
const INDEXABLE = new Set(['.pdf', '.docx', '.xlsx', '.pptx', '.txt', '.md', '.csv']);

function FilesTab({ onInjectFile }: { onInjectFile: (file: InjectedFile) => void }) {
  // 扁平 map 存储：key=目录路径, value=该目录的直接子项
  const [dirCache, setDirCache] = useState<Record<string, FileInfo[]>>({});
  const dirCacheRef = useRef(dirCache);
  dirCacheRef.current = dirCache;
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [loadingDirs, setLoadingDirs] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [indexing, setIndexing] = useState<string | null>(null);
  const [injecting, setInjecting] = useState<string | null>(null);
  const toast = useToast();
  const confirm = useConfirm();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const showToast = toast.show;

  // 加载某个目录的子项
  const loadDir = useCallback(async (dirPath: string) => {
    setLoadingDirs(prev => new Set(prev).add(dirPath));
    try {
      const data = await getFiles(dirPath);
      setDirCache(prev => ({ ...prev, [dirPath]: data }));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      setLoadingDirs(prev => { const next = new Set(prev); next.delete(dirPath); return next; });
    }
  }, []);

  // 初始加载根目录
  useEffect(() => { loadDir(''); }, [loadDir]);

  const rootLoading = loadingDirs.has('') && !dirCache[''];

  // 刷新：清空缓存，重新加载根 + 所有已展开目录
  const handleRefresh = useCallback(async () => {
    setDirCache({});
    setError(null);
    await loadDir('');
    for (const dir of expanded) {
      loadDir(dir);
    }
  }, [expanded, loadDir]);

  // 展开/折叠目录（用 ref 读 dirCache 避免 stale closure）
  const toggleDir = useCallback((dirPath: string) => {
    setExpanded(prev => {
      const next = new Set(prev);
      if (next.has(dirPath)) {
        next.delete(dirPath);
      } else {
        next.add(dirPath);
        if (!dirCacheRef.current[dirPath]) {
          loadDir(dirPath);
        }
      }
      return next;
    });
  }, [loadDir]);

  // 上传到根目录
  const handleUpload = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    setError(null);
    try {
      let succeeded = 0;
      const errors: string[] = [];
      for (let i = 0; i < fileList.length; i++) {
        setUploadProgress(0);
        try {
          await uploadFileWithProgress(fileList[i], '', (pct) => setUploadProgress(pct));
          succeeded++;
        } catch {
          errors.push(fileList[i].name);
        } finally {
          setUploadProgress(null);
        }
      }
      if (errors.length > 0) {
        setError(`${errors.length} 个文件上传失败: ${errors.join(', ')}`);
        if (succeeded > 0) showToast(`${succeeded}/${fileList.length} 个文件上传成功`);
      } else {
        showToast(`${fileList.length} 个文件上传成功`);
      }
      // 刷新根目录
      await loadDir('');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '上传失败');
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  // 索引
  const handleIndex = async (path: string) => {
    setIndexing(path);
    try {
      const res = await indexFile(path);
      showToast(`已索引 ${res.chunks} 个文本块`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '索引失败');
    } finally {
      setIndexing(null);
    }
  };

  // 删除：从 dirCache 中移除节点（纯前端）
  const handleDelete = async (filePath: string, name: string) => {
    const ok = await confirm({
      title: '删除文件',
      description: `确定要删除「${name}」吗？此操作不可撤销。`,
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (!ok) return;
    try {
      await deleteFile(filePath);
      showToast(`已删除 ${name}`);
      // 从 dirCache 中移除该项
      const parentPath = filePath.includes('/') ? filePath.substring(0, filePath.lastIndexOf('/')) : '';
      setDirCache(prev => {
        const parentFiles = prev[parentPath];
        if (!parentFiles) return prev;
        return { ...prev, [parentPath]: parentFiles.filter(f => f.path !== filePath) };
      });
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '删除失败');
    }
  };

  // 注入
  const handleInject = async (file: FileInfo) => {
    setInjecting(file.path);
    try {
      const parsed = await parseFile(file.path);
      onInjectFile({ name: file.name, path: file.path, content: parsed.content });
      showToast(parsed.truncated ? `已注入 ${file.name}（内容已截断）` : `已注入 ${file.name}`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '解析失败');
    } finally {
      setInjecting(null);
    }
  };

  // 拖拽上传
  const [dragOver, setDragOver] = useState(false);
  const onDragOver = useCallback((e: React.DragEvent) => { e.preventDefault(); setDragOver(true); }, []);
  const onDragLeave = useCallback(() => setDragOver(false), []);
  const handleUploadRef = useRef(handleUpload);
  handleUploadRef.current = handleUpload;
  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    handleUploadRef.current(e.dataTransfer.files);
  }, []);

  const rootFiles = dirCache[''] ?? [];

  // 搜索过滤：在所有已加载的文件中搜索
  const matchesSearch = useCallback((name: string) => {
    if (!search) return true;
    return name.toLowerCase().includes(search.toLowerCase());
  }, [search]);

  return (
    <div
      className={`flex-1 flex flex-col overflow-hidden ${dragOver ? 'ring-2 ring-indigo-500 ring-inset rounded-lg' : ''}`}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
      aria-label="拖拽上传文件"
    >
      <input ref={fileInputRef} type="file" multiple className="hidden" onChange={(e) => handleUpload((e.target as HTMLInputElement).files)} />

      {/* Toolbar */}
      <div className="flex gap-2 mb-3 shrink-0">
        <div className="relative flex-1">
          <Search className="absolute left-2 top-2.5 h-4 w-4 text-zinc-400" />
          <Input
            placeholder="搜索文件..."
            value={search}
            onChange={(e) => setSearch((e.target as HTMLInputElement).value)}
            className="pl-8 bg-zinc-900 border-zinc-800 text-sm h-9"
          />
        </div>
        <Button variant="ghost" size="icon" className="h-9 w-9 text-zinc-400 hover:text-indigo-400" onClick={() => fileInputRef.current?.click()} disabled={uploading} title="上传文件（根目录）">
          {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
        </Button>
        <Button variant="ghost" size="icon" className="h-9 w-9 text-zinc-400 hover:text-zinc-100" onClick={handleRefresh} title="刷新">
          <RefreshCw className="w-4 h-4" />
        </Button>
      </div>

      {/* Toast */}
      {toast.message && (
        <div className="mb-2 px-3 py-1.5 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400 shrink-0">
          {toast.message}
        </div>
      )}

      {/* Upload progress */}
      {uploadProgress !== null && (
        <div className="mb-2 shrink-0">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-zinc-400">上传中...</span>
            <span className="text-xs text-zinc-500">{uploadProgress}%</span>
          </div>
          <div className="h-1.5 rounded-full bg-zinc-800 overflow-hidden">
            <div className="h-full bg-indigo-500 transition-all duration-300 rounded-full" style={{ width: `${uploadProgress}%` }} />
          </div>
        </div>
      )}

      {/* File tree */}
      <ScrollArea className="flex-1 -mx-4 px-4">
        {rootLoading && <div className="text-sm text-zinc-500 py-4 text-center">加载中...</div>}
        {error && (
          <div className="flex items-center gap-2 text-sm text-red-400 py-4">
            <AlertCircle className="w-4 h-4" /> {error}
          </div>
        )}

        {!rootLoading && !error && rootFiles.length === 0 && (
          <div className="text-center py-8 text-zinc-500">
            <Upload className="w-8 h-8 mx-auto mb-2 text-zinc-700" />
            <p className="text-sm">拖拽文件到这里上传</p>
            <p className="text-xs mt-1">支持 PDF、Word、Excel、PPT、TXT、MD、CSV</p>
          </div>
        )}

        <div className="space-y-0.5" role="tree" aria-label="文件树">
          {rootFiles.filter(f => f.is_dir || matchesSearch(f.name)).map((f) => (
            <FileTreeNode
              key={f.path}
              file={f}
              depth={0}
              dirCache={dirCache}
              expanded={expanded}
              loadingDirs={loadingDirs}
              indexing={indexing}
              injecting={injecting}
              matchesSearch={matchesSearch}
              onToggle={toggleDir}
              onIndex={handleIndex}
              onInject={handleInject}
              onDelete={handleDelete}
            />
          ))}
        </div>
      </ScrollArea>
    </div>
  );
}

// 递归树节点组件
function FileTreeNode({
  file, depth, dirCache, expanded, loadingDirs, indexing, injecting, matchesSearch,
  onToggle, onIndex, onInject, onDelete,
}: {
  file: FileInfo;
  depth: number;
  dirCache: Record<string, FileInfo[]>;
  expanded: Set<string>;
  loadingDirs: Set<string>;
  indexing: string | null;
  injecting: string | null;
  matchesSearch: (name: string) => boolean;
  onToggle: (path: string) => void;
  onIndex: (path: string) => void;
  onInject: (file: FileInfo) => void;
  onDelete: (path: string, name: string) => void;
}) {
  const isExpanded = expanded.has(file.path);
  const isLoading = loadingDirs.has(file.path);
  const children = dirCache[file.path];
  const ext = file.name.includes('.') ? '.' + file.name.split('.').pop()!.toLowerCase() : '';
  const canIndex = !file.is_dir && INDEXABLE.has(ext);
  const isIndexing = indexing === file.path;

  return (
    <div role="treeitem">
      <div
        className="group flex items-center gap-0.5 py-1 hover:bg-zinc-800/50 rounded-md"
        style={{ paddingLeft: `${depth * 16 + 8}px`, paddingRight: '8px' }}
      >
        {/* 展开/折叠指示器 */}
        {file.is_dir ? (
          <button onClick={() => onToggle(file.path)} className="p-0.5 shrink-0 text-zinc-500 hover:text-zinc-300">
            {isLoading ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : isExpanded ? (
              <ChevronDown className="w-3.5 h-3.5" />
            ) : (
              <ChevronRight className="w-3.5 h-3.5" />
            )}
          </button>
        ) : (
          <span className="w-[18px] shrink-0" />
        )}

        {/* 图标 + 文件名 */}
        <button
          onClick={() => file.is_dir ? onToggle(file.path) : onInject(file)}
          className="flex items-center gap-1.5 flex-1 min-w-0 text-left"
        >
          {file.is_dir ? (
            isExpanded ? <FolderOpen className="w-4 h-4 text-amber-400 shrink-0" /> : <Folder className="w-4 h-4 text-amber-400 shrink-0" />
          ) : (
            <FileText className="w-4 h-4 text-zinc-400 shrink-0" />
          )}
          <span className="text-sm text-zinc-300 truncate">{file.name}</span>
          {!file.is_dir && <span className="text-[10px] text-zinc-500 shrink-0">{formatSize(file.size)}</span>}
        </button>

        {/* 操作按钮 */}
        <div className="flex gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity shrink-0">
          {canIndex && (
            <button onClick={() => onIndex(file.path)} disabled={isIndexing} className="p-1 rounded text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10" title="索引到知识库">
              {isIndexing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Zap className="w-3.5 h-3.5" />}
            </button>
          )}
          {!file.is_dir && (
            <button onClick={() => onInject(file)} disabled={injecting === file.path} className="p-1 rounded text-zinc-500 hover:text-emerald-400 hover:bg-emerald-500/10" title="注入到对话上下文">
              {injecting === file.path ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Paperclip className="w-3.5 h-3.5" />}
            </button>
          )}
          {!file.is_dir && (
            <button onClick={() => onDelete(file.path, file.name)} className="p-1 rounded text-zinc-500 hover:text-red-400 hover:bg-red-500/10" title="删除">
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* 子节点 */}
      {file.is_dir && isExpanded && children && (
        <div role="group">
          {children.filter(c => c.is_dir || matchesSearch(c.name)).map((child) => (
            <FileTreeNode
              key={child.path}
              file={child}
              depth={depth + 1}
              dirCache={dirCache}
              expanded={expanded}
              loadingDirs={loadingDirs}
              indexing={indexing}
              injecting={injecting}
              matchesSearch={matchesSearch}
              onToggle={onToggle}
              onIndex={onIndex}
              onInject={onInject}
              onDelete={onDelete}
            />
          ))}
          {children.length === 0 && (
            <div style={{ paddingLeft: `${(depth + 1) * 16 + 8}px` }} className="text-xs text-zinc-600 py-1">
              空目录
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Memory Tab ──

function MemoryTab() {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [newKey, setNewKey] = useState('');
  const [newValue, setNewValue] = useState('');
  const [newCategory, setNewCategory] = useState('general');
  const [saving, setSaving] = useState(false);
  const toast = useToast();
  const reqId = useRef(0);

  const load = async () => {
    const id = ++reqId.current;
    setLoading(true);
    setError(null);
    try {
      const data = await getMemory();
      if (id !== reqId.current) return;
      setMemories(data);
    } catch (e: unknown) {
      if (id !== reqId.current) return;
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      if (id === reqId.current) setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const showToastMsg = toast.show;
  const confirm = useConfirm();

  const handleAdd = async () => {
    if (!newKey.trim() || !newValue.trim()) return;
    setSaving(true);
    try {
      await putMemory(newKey.trim(), newValue.trim(), newCategory.trim() || 'general');
      showToastMsg('记忆已保存');
      setNewKey('');
      setNewValue('');
      setNewCategory('general');
      setShowAdd(false);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (key: string) => {
    const ok = await confirm({
      title: '删除记忆',
      description: `确定要删除记忆「${key}」吗？此操作不可撤销。`,
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (!ok) return;
    try {
      await deleteMemory(key);
      showToastMsg('已删除');
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '删除失败');
    }
  };

  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [editValue, setEditValue] = useState('');

  const startEdit = (m: MemoryItem) => {
    setEditingKey(m.key);
    setEditValue(m.value);
  };

  const handleEdit = async (key: string, category: string) => {
    if (!editValue.trim()) return;
    try {
      await putMemory(key, editValue.trim(), category);
      showToastMsg('已更新');
      setEditingKey(null);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '更新失败');
    }
  };

  // Group by category
  const grouped = memories.reduce<Record<string, MemoryItem[]>>((acc, m) => {
    (acc[m.category] ??= []).push(m);
    return acc;
  }, {});

  return (
    <ScrollArea className="flex-1 -mx-4 px-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
          <BrainCircuit className="w-4 h-4" /> 长期记忆
        </h3>
        <div className="flex gap-1">
          <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-indigo-400" onClick={() => setShowAdd(!showAdd)} title="新增记忆">
            <Plus className="w-3 h-3" />
          </Button>
          <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-zinc-100" onClick={load}>
            <RefreshCw className="w-3 h-3" />
          </Button>
        </div>
      </div>

      {/* Toast */}
      {toast.message && (
        <div className="mb-2 px-3 py-1.5 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400">
          {toast.message}
        </div>
      )}

      {/* Add form */}
      {showAdd && (
        <div className="mb-4 p-3 rounded-lg bg-zinc-900 border border-zinc-800 space-y-2">
          <Input
            placeholder="键 (key)"
            value={newKey}
            onChange={(e) => setNewKey((e.target as HTMLInputElement).value)}
            className="bg-zinc-800 border-zinc-700 text-sm h-8"
          />
          <Input
            placeholder="值 (value)"
            value={newValue}
            onChange={(e) => setNewValue((e.target as HTMLInputElement).value)}
            className="bg-zinc-800 border-zinc-700 text-sm h-8"
          />
          <Input
            placeholder="分类 (默认 general)"
            value={newCategory}
            onChange={(e) => setNewCategory((e.target as HTMLInputElement).value)}
            className="bg-zinc-800 border-zinc-700 text-sm h-8"
          />
          <div className="flex gap-2 justify-end">
            <Button variant="ghost" size="sm" onClick={() => setShowAdd(false)} className="text-xs h-7">取消</Button>
            <Button size="sm" onClick={handleAdd} disabled={saving || !newKey.trim() || !newValue.trim()} className="text-xs h-7 bg-indigo-600 hover:bg-indigo-700">
              {saving ? '保存中...' : '保存'}
            </Button>
          </div>
        </div>
      )}

      {loading && <div className="text-sm text-zinc-500 py-4 text-center">加载中...</div>}
      {error && <div className="text-sm text-red-400 py-2">{error}</div>}
      {!loading && memories.length === 0 && (
        <div className="text-sm text-zinc-500 py-4 text-center">暂无记忆</div>
      )}

      <div className="space-y-4" role="list" aria-label="记忆列表">
        {(Object.entries(grouped) as [string, MemoryItem[]][]).map(([category, items]) => (
          <div key={category}>
            <div className="text-xs text-zinc-500 uppercase tracking-wider mb-2 flex items-center gap-2">
              <BookOpen className="w-3 h-3" />
              {category}
              <Badge variant="secondary" className="text-[10px] bg-zinc-800">{items.length}</Badge>
            </div>
            <div className="space-y-1">
              {items.map((m) => (
                <div key={m.key} className="group p-2 rounded-lg bg-zinc-900 border border-zinc-800 text-xs">
                  {editingKey === m.key ? (
                    <div className="space-y-1.5">
                      <div className="text-zinc-300 font-medium">{m.key}</div>
                      <Input
                        value={editValue}
                        onChange={(e) => setEditValue((e.target as HTMLInputElement).value)}
                        className="bg-zinc-800 border-zinc-700 text-sm h-7"
                        autoFocus
                        onKeyDown={(e) => { if (e.key === 'Enter') handleEdit(m.key, m.category); if (e.key === 'Escape') setEditingKey(null); }}
                      />
                      <div className="flex gap-1.5 justify-end">
                        <Button variant="ghost" size="sm" onClick={() => setEditingKey(null)} className="text-[10px] h-6 px-2">取消</Button>
                        <Button size="sm" onClick={() => handleEdit(m.key, m.category)} className="text-[10px] h-6 px-2 bg-indigo-600 hover:bg-indigo-700">保存</Button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-start gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="text-zinc-300 font-medium">{m.key}</div>
                        <div className="text-zinc-500 mt-0.5 line-clamp-2">{m.value}</div>
                      </div>
                      <div className="flex gap-0.5 opacity-0 group-hover:opacity-100 shrink-0">
                        <button
                          onClick={() => startEdit(m)}
                          className="p-1 text-zinc-500 hover:text-indigo-400"
                          title="编辑"
                        >
                          <Pencil className="w-3 h-3" />
                        </button>
                        <button
                          onClick={() => handleDelete(m.key)}
                          className="p-1 text-zinc-500 hover:text-red-400"
                          title="删除"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </ScrollArea>
  );
}
