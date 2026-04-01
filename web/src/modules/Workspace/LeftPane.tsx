import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { FileText, Folder, FolderOpen, Search, Database, RefreshCw, AlertCircle, Upload, Trash2, Zap, Loader2, Plus, Paperclip, Pencil, Plug, ChevronRight, ChevronDown, Activity, MessageSquare, Check, X } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { listProjectSessions, deleteSession, renameSession, type SessionInfo } from '../../lib/api';
import { getFileTree, createDirectory, uploadFileVFS, deleteFileVFS, indexFileVFS, type VFSNode } from '../../lib/cloud-api';
import { useToast } from '../../hooks/useToast';
import { useConfirm } from '../../components/ConfirmDialog';
import { useProjectContext } from '../../contexts/ProjectContext';
import type { TokenUsage } from '../../hooks/useAgent';
import type { InjectedFile } from './Workspace';

interface LeftPaneProps {
  onInjectFile: (file: InjectedFile) => void;
  injectedFiles: InjectedFile[];
  usage: TokenUsage | null;
  projectId: string;
  currentSessionId: string | null;
  onSwitchSession: (sessionId: string) => Promise<void>;
  onNewSession: () => void;
}

export function LeftPane({ onInjectFile, injectedFiles, usage, projectId, currentSessionId, onSwitchSession, onNewSession }: LeftPaneProps) {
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
            <TabsTrigger value="context" className="text-xs text-zinc-400 hover:text-white transition-colors">上下文</TabsTrigger>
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
          <ContextTab
            injectedFiles={injectedFiles}
            usage={usage}
            projectId={projectId}
            currentSessionId={currentSessionId}
            onSwitchSession={onSwitchSession}
            onNewSession={onNewSession}
          />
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

/** 从扁平 VFSNode[] 构建 parent_id → children 的映射 */
function buildChildrenMap(nodes: VFSNode[]): Map<string | null, VFSNode[]> {
  const map = new Map<string | null, VFSNode[]>();
  for (const n of nodes) {
    const key = n.parent_id;
    const arr = map.get(key);
    if (arr) arr.push(n);
    else map.set(key, [n]);
  }
  // 目录排前面，同类按名称排序
  for (const arr of map.values()) {
    arr.sort((a, b) => {
      if (a.type !== b.type) return a.type === 'directory' ? -1 : 1;
      return a.name.localeCompare(b.name);
    });
  }
  return map;
}

function FilesTab({ onInjectFile }: { onInjectFile: (file: InjectedFile) => void }) {
  const { activeProject } = useProjectContext();
  const projectId = activeProject?.id ?? '';

  // 扁平节点列表，childrenMap 由 useMemo 自动派生
  const [nodes, setNodes] = useState<VFSNode[]>([]);
  const childrenMap = useMemo(() => buildChildrenMap(nodes), [nodes]);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [indexing, setIndexing] = useState<string | null>(null);
  const [creatingDir, setCreatingDir] = useState(false);
  const [newDirName, setNewDirName] = useState('');
  const toast = useToast();
  const confirm = useConfirm();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const showToast = toast.show;

  // 一次性加载整棵树
  const loadTree = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getFileTree(projectId);
      setNodes(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => { loadTree(); }, [loadTree]);

  const rootNodes = childrenMap.get(null) ?? [];

  // 刷新
  const handleRefresh = useCallback(async () => {
    setError(null);
    await loadTree();
  }, [loadTree]);

  // 展开/折叠目录
  const toggleDir = useCallback((nodeId: string) => {
    setExpanded(prev => {
      const next = new Set(prev);
      if (next.has(nodeId)) next.delete(nodeId);
      else next.add(nodeId);
      return next;
    });
  }, []);

  // 上传文件（可指定目标目录）
  // 用 ref 而非 state：避免 setState 异步导致 onFileInputChange 读到旧值
  const uploadTargetDirRef = useRef<string | undefined>(undefined);
  const handleUpload = useCallback(async (fileList: FileList | null, directoryId?: string) => {
    if (!fileList || fileList.length === 0 || !projectId) return;
    setUploading(true);
    setError(null);
    try {
      let succeeded = 0;
      const errors: string[] = [];
      for (let i = 0; i < fileList.length; i++) {
        setUploadProgress(0);
        try {
          await uploadFileVFS(projectId, fileList[i], directoryId, (pct) => setUploadProgress(pct));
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
      await loadTree();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '上传失败');
    } finally {
      setUploading(false);
      uploadTargetDirRef.current = undefined;
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  }, [projectId, showToast, loadTree]);

  // 点击目录上传按钮：记住目标目录，打开文件选择器
  const handleUploadToDir = useCallback((dirId: string) => {
    uploadTargetDirRef.current = dirId;
    setExpanded(prev => new Set(prev).add(dirId));
    fileInputRef.current?.click();
  }, []);

  // 文件选择器 onChange：从 ref 读取目标目录（同步，无闭包过期问题）
  const onFileInputChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    handleUpload(e.target.files, uploadTargetDirRef.current);
  }, [handleUpload]);

  // 索引
  const handleIndex = async (fileId: string) => {
    if (!projectId) return;
    setIndexing(fileId);
    try {
      await indexFileVFS(fileId, projectId);
      showToast('索引任务已提交');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '索引失败');
    } finally {
      setIndexing(null);
    }
  };

  // 删除
  const handleDelete = async (fileId: string, name: string) => {
    const ok = await confirm({
      title: '删除文件',
      description: `确定要删除「${name}」吗？此操作不可撤销。`,
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (!ok) return;
    try {
      await deleteFileVFS(fileId);
      showToast(`已删除 ${name}`);
      // 前端移除节点，childrenMap 由 useMemo 自动重建
      setNodes(prev => prev.filter(n => n.id !== fileId));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '删除失败');
    }
  };

  // 注入文件引用到对话（不下载内容，由 agent 自行读取）
  const handleInject = (node: VFSNode) => {
    onInjectFile({ id: node.id, name: node.name, path: node.path, size: node.size });
    showToast(`已引用 ${node.name}`);
  };

  // 创建文件夹
  const handleCreateDir = async () => {
    if (!newDirName.trim() || !projectId) return;
    setCreatingDir(true);
    try {
      await createDirectory(projectId, newDirName.trim());
      showToast(`已创建文件夹「${newDirName.trim()}」`);
      setNewDirName('');
      await loadTree();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '创建失败');
    } finally {
      setCreatingDir(false);
    }
  };

  // 拖拽到目录节点上传
  const handleDropToDir = useCallback((dirId: string | null, files: FileList) => {
    handleUpload(files, dirId ?? undefined);
    // 展开目标目录
    if (dirId) setExpanded(prev => new Set(prev).add(dirId));
  }, [handleUpload]);

  // 外层容器拖拽（上传到根目录）
  const [dragOver, setDragOver] = useState(false);
  const onDragOver = useCallback((e: React.DragEvent) => { e.preventDefault(); setDragOver(true); }, []);
  const onDragLeave = useCallback(() => setDragOver(false), []);
  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    handleUpload(e.dataTransfer.files);
  }, [handleUpload]);

  // 搜索过滤
  const matchesSearch = useCallback((name: string) => {
    if (!search) return true;
    return name.toLowerCase().includes(search.toLowerCase());
  }, [search]);

  // 未选择项目时的提示
  if (!projectId) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center text-center px-4">
        <Folder className="w-8 h-8 text-zinc-700 mb-2" />
        <p className="text-sm text-zinc-500">请先选择一个项目</p>
      </div>
    );
  }

  return (
    <div
      className={`flex-1 flex flex-col overflow-hidden ${dragOver ? 'ring-2 ring-indigo-500 ring-inset rounded-lg' : ''}`}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
      aria-label="拖拽上传文件"
    >
      <input ref={fileInputRef} type="file" multiple className="hidden" onChange={onFileInputChange} />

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
        <Button variant="ghost" size="icon" className="h-9 w-9 text-zinc-400 hover:text-indigo-400" onClick={() => { uploadTargetDirRef.current = undefined; fileInputRef.current?.click(); }} disabled={uploading} title="上传文件">
          {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
        </Button>
        <Button variant="ghost" size="icon" className="h-9 w-9 text-zinc-400 hover:text-zinc-100" onClick={handleRefresh} title="刷新">
          <RefreshCw className="w-4 h-4" />
        </Button>
      </div>

      {/* 新建文件夹（内联输入） */}
      {creatingDir ? (
        <div className="flex gap-1.5 mb-2 shrink-0">
          <Input
            placeholder="文件夹名称"
            value={newDirName}
            onChange={(e) => setNewDirName((e.target as HTMLInputElement).value)}
            onKeyDown={(e) => { if (e.key === 'Enter') handleCreateDir(); if (e.key === 'Escape') setCreatingDir(false); }}
            className="bg-zinc-900 border-zinc-800 text-sm h-8 flex-1"
            autoFocus
          />
          <Button size="sm" className="h-8 text-xs bg-indigo-600 hover:bg-indigo-700" onClick={handleCreateDir}>创建</Button>
          <Button variant="ghost" size="sm" className="h-8 text-xs" onClick={() => setCreatingDir(false)}>取消</Button>
        </div>
      ) : (
        <button onClick={() => setCreatingDir(true)} className="flex items-center gap-1.5 mb-2 text-xs text-zinc-500 hover:text-indigo-400 transition-colors shrink-0">
          <Plus className="w-3.5 h-3.5" /> 新建文件夹
        </button>
      )}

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
        {loading && <div className="text-sm text-zinc-500 py-4 text-center">加载中...</div>}
        {error && (
          <div className="flex items-center gap-2 text-sm text-red-400 py-4">
            <AlertCircle className="w-4 h-4" /> {error}
          </div>
        )}

        {!loading && !error && rootNodes.length === 0 && (
          <div className="text-center py-8 text-zinc-500">
            <Upload className="w-8 h-8 mx-auto mb-2 text-zinc-700" />
            <p className="text-sm">拖拽文件到这里上传</p>
            <p className="text-xs mt-1">支持 PDF、Word、Excel、PPT、TXT、MD、CSV</p>
          </div>
        )}

        <div className="space-y-0.5" role="tree" aria-label="文件树">
          {rootNodes.filter(n => n.type === 'directory' || matchesSearch(n.name)).map((n) => (
            <FileTreeNode
              key={n.id}
              node={n}
              depth={0}
              childrenMap={childrenMap}
              expanded={expanded}
              indexing={indexing}
              uploading={uploading}
              matchesSearch={matchesSearch}
              onToggle={toggleDir}
              onIndex={handleIndex}
              onInject={handleInject}
              onDelete={handleDelete}
              onUploadToDir={handleUploadToDir}
              onDropToDir={handleDropToDir}
            />
          ))}
        </div>
      </ScrollArea>
    </div>
  );
}

// 递归树节点组件
function FileTreeNode({
  node, depth, childrenMap, expanded, indexing, uploading, matchesSearch,
  onToggle, onIndex, onInject, onDelete, onUploadToDir, onDropToDir,
}: {
  node: VFSNode;
  depth: number;
  childrenMap: Map<string | null, VFSNode[]>;
  expanded: Set<string>;
  indexing: string | null;
  uploading: boolean;
  matchesSearch: (name: string) => boolean;
  onToggle: (id: string) => void;
  onIndex: (id: string) => void;
  onInject: (node: VFSNode) => void;
  onDelete: (id: string, name: string) => void;
  onUploadToDir: (dirId: string) => void;
  onDropToDir: (dirId: string | null, files: FileList) => void;
}) {
  const isDir = node.type === 'directory';
  const isExpanded = expanded.has(node.id);
  const children = childrenMap.get(node.id);
  const ext = node.name.includes('.') ? '.' + node.name.split('.').pop()!.toLowerCase() : '';
  const canIndex = !isDir && INDEXABLE.has(ext);
  const isIndexing = indexing === node.id;

  // 目录节点的拖拽高亮（仅目录使用）
  const [dirDragOver, setDirDragOver] = useState(false);

  return (
    <div role="treeitem">
      <div
        className={`group flex items-center gap-0.5 py-1 rounded-md ${
          dirDragOver ? 'bg-indigo-500/20 ring-1 ring-indigo-500/50' : 'hover:bg-zinc-800/50'
        }`}
        style={{ paddingLeft: `${depth * 16 + 8}px`, paddingRight: '8px' }}
        onDragOver={isDir ? (e) => { e.preventDefault(); e.stopPropagation(); setDirDragOver(true); } : undefined}
        onDragLeave={isDir ? (e) => { e.stopPropagation(); setDirDragOver(false); } : undefined}
        onDrop={isDir ? (e) => {
          e.preventDefault(); e.stopPropagation(); setDirDragOver(false);
          if (e.dataTransfer.files.length > 0) onDropToDir(node.id, e.dataTransfer.files);
        } : undefined}
      >
        {/* 展开/折叠指示器 */}
        {isDir ? (
          <button onClick={() => onToggle(node.id)} className="p-0.5 shrink-0 text-zinc-500 hover:text-zinc-300">
            {isExpanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
          </button>
        ) : (
          <span className="w-[18px] shrink-0" />
        )}

        {/* 图标 + 文件名 */}
        <button
          onClick={() => isDir ? onToggle(node.id) : onInject(node)}
          className="flex items-center gap-1.5 flex-1 min-w-0 text-left"
        >
          {isDir ? (
            isExpanded ? <FolderOpen className="w-4 h-4 text-amber-400 shrink-0" /> : <Folder className="w-4 h-4 text-amber-400 shrink-0" />
          ) : (
            <FileText className="w-4 h-4 text-zinc-400 shrink-0" />
          )}
          <span className="text-sm text-zinc-300 truncate">{node.name}</span>
          {!isDir && node.size != null && <span className="text-[10px] text-zinc-500 shrink-0">{formatSize(node.size)}</span>}
        </button>

        {/* 操作按钮 */}
        <div className="flex gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity shrink-0">
          {isDir && (
            <button onClick={() => onUploadToDir(node.id)} disabled={uploading} className="p-1 rounded text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10" title="上传文件到此目录">
              <Upload className="w-3.5 h-3.5" />
            </button>
          )}
          {canIndex && (
            <button onClick={() => onIndex(node.id)} disabled={isIndexing} className="p-1 rounded text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10" title="索引到知识库">
              {isIndexing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Zap className="w-3.5 h-3.5" />}
            </button>
          )}
          {!isDir && (
            <button onClick={() => onInject(node)} className="p-1 rounded text-zinc-500 hover:text-emerald-400 hover:bg-emerald-500/10" title="引用到对话">
              <Paperclip className="w-3.5 h-3.5" />
            </button>
          )}
          <button onClick={() => onDelete(node.id, node.name)} className="p-1 rounded text-zinc-500 hover:text-red-400 hover:bg-red-500/10" title="删除">
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* 子节点 */}
      {isDir && isExpanded && (
        <div role="group">
          {(children ?? []).filter(c => c.type === 'directory' || matchesSearch(c.name)).map((child) => (
            <FileTreeNode
              key={child.id}
              node={child}
              depth={depth + 1}
              childrenMap={childrenMap}
              expanded={expanded}
              indexing={indexing}
              uploading={uploading}
              matchesSearch={matchesSearch}
              onToggle={onToggle}
              onIndex={onIndex}
              onInject={onInject}
              onDelete={onDelete}
              onUploadToDir={onUploadToDir}
              onDropToDir={onDropToDir}
            />
          ))}
          {(!children || children.length === 0) && (
            <div style={{ paddingLeft: `${(depth + 1) * 16 + 8}px` }} className="text-xs text-zinc-600 py-1">
              {dirDragOver ? '松开以上传到此目录' : '空目录'}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Context Tab ──

function formatTokens(n: number): string {
  if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return String(n);
}

/**
 * 将 SDK 模型 ID 格式化为可读名称。
 * 支持格式:
 *   "claude-sonnet-4-20250514"   → "Claude Sonnet 4"
 *   "claude-opus-4-1-20250514"   → "Claude Opus 4.1"
 *   "claude-3-5-sonnet-20241022" → "Claude Sonnet 3.5"
 */
function formatModelName(model: string): string {
  // 新格式: claude-{family}-{ver}(-{date})
  const newFmt = model.match(/^claude-([a-z]+)-(\d+(?:[.-]\d+)?)/);
  if (newFmt) {
    const family = newFmt[1].charAt(0).toUpperCase() + newFmt[1].slice(1);
    const version = newFmt[2].replace('-', '.');
    return `Claude ${family} ${version}`;
  }
  // 旧格式: claude-{major}-{minor}-{family}(-{date})
  const oldFmt = model.match(/^claude-(\d+)-(\d+)-([a-z]+)/);
  if (oldFmt) {
    const family = oldFmt[3].charAt(0).toUpperCase() + oldFmt[3].slice(1);
    return `Claude ${family} ${oldFmt[1]}.${oldFmt[2]}`;
  }
  return model;
}

interface ContextTabProps {
  injectedFiles: InjectedFile[];
  usage: TokenUsage | null;
  projectId: string;
  currentSessionId: string | null;
  onSwitchSession: (sessionId: string) => Promise<void>;
  onNewSession: () => void;
}

function ContextTab({ injectedFiles, usage, projectId, currentSessionId, onSwitchSession, onNewSession }: ContextTabProps) {

  // ── 会话列表状态 ──
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState('');
  const confirm = useConfirm();

  const loadSessions = useCallback(async () => {
    if (!projectId) return;
    setSessionsLoading(true);
    try {
      const data = await listProjectSessions(projectId);
      setSessions(data);
    } catch {
      // 静默处理
    } finally {
      setSessionsLoading(false);
    }
  }, [projectId]);

  // 项目切换时重新加载会话列表
  useEffect(() => { loadSessions(); }, [loadSessions]);

  // 当 currentSessionId 变化且不在列表中时（新建会话后），刷新一次列表
  const refreshedForSession = useRef<string | null>(null);
  useEffect(() => {
    if (
      currentSessionId &&
      currentSessionId !== refreshedForSession.current &&
      sessions.length > 0 &&
      !sessions.some(s => s.session_id === currentSessionId)
    ) {
      refreshedForSession.current = currentSessionId;
      loadSessions();
    }
  }, [currentSessionId, sessions, loadSessions]);

  const handleSessionChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    const value = e.target.value;
    if (value === '__new__') {
      onNewSession();
    } else if (value) {
      onSwitchSession(value);
    }
  }, [onSwitchSession, onNewSession]);

  const handleDeleteSession = useCallback(async () => {
    if (!currentSessionId) return;
    const currentTitle = sessions.find(s => s.session_id === currentSessionId)?.title || '当前会话';
    const ok = await confirm({
      title: '删除会话',
      description: `确定要删除「${currentTitle}」吗？对话记录将永久丢失。`,
      confirmLabel: '删除',
      variant: 'destructive',
    });
    if (!ok) return;
    try {
      await deleteSession(currentSessionId);
      // 切换到下一个可用会话，或新建空会话
      const remaining = sessions.filter(s => s.session_id !== currentSessionId);
      if (remaining.length > 0) {
        await onSwitchSession(remaining[0].session_id);
      } else {
        onNewSession();
      }
      await loadSessions();
    } catch {
      // 静默处理
    }
  }, [currentSessionId, sessions, confirm, onSwitchSession, onNewSession, loadSessions]);

  const handleStartRename = useCallback((session: SessionInfo) => {
    setRenamingId(session.session_id);
    setRenameValue(session.title);
  }, []);

  const handleConfirmRename = useCallback(async () => {
    if (!renamingId || !renameValue.trim()) return;
    try {
      await renameSession(renamingId, renameValue.trim());
      setRenamingId(null);
      await loadSessions();
    } catch {
      // 静默处理
    }
  }, [renamingId, renameValue, loadSessions]);

  // 上下文占用计算 — 用最新一轮 inputTokens 近似当前上下文窗口占用
  // 模型上下文窗口: Sonnet/Opus 4 均为 200K
  const MAX_CONTEXT = 200_000;
  const { contextTokens, contextPct } = useMemo(() => {
    const ctx = usage?.inputTokens ?? 0;
    return { contextTokens: ctx, contextPct: Math.min(100, Math.round((ctx / MAX_CONTEXT) * 100)) };
  }, [usage]);

  /** 格式化会话时间 */
  const formatSessionDate = (dateStr: string) => {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    const now = new Date();
    const diff = now.getTime() - d.getTime();
    if (diff < 86400000) return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    if (diff < 604800000) return d.toLocaleDateString('zh-CN', { weekday: 'short', hour: '2-digit', minute: '2-digit' });
    return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' });
  };

  return (
    <ScrollArea className="flex-1 -mx-4 px-4">
      <div className="space-y-5">

        {/* ── Section 1: 会话切换 ── */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
              <MessageSquare className="w-4 h-4" /> 会话
            </h3>
            <div className="flex gap-1">
              <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-indigo-400" onClick={onNewSession} title="新建会话">
                <Plus className="w-3 h-3" />
              </Button>
              {currentSessionId && (
                <>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 text-zinc-400 hover:text-indigo-400"
                    onClick={() => {
                      const s = sessions.find(s => s.session_id === currentSessionId);
                      if (s) handleStartRename(s);
                    }}
                    title="重命名会话"
                  >
                    <Pencil className="w-3 h-3" />
                  </Button>
                  <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-red-400" onClick={handleDeleteSession} title="删除当前会话">
                    <Trash2 className="w-3 h-3" />
                  </Button>
                </>
              )}
            </div>
          </div>

          {/* 会话下拉选择器 */}
          <div className="bg-zinc-900 rounded-lg border border-zinc-800 overflow-hidden">
            {renamingId ? (
              <div className="flex items-center gap-1 p-2">
                <Input
                  value={renameValue}
                  onChange={(e) => setRenameValue((e.target as HTMLInputElement).value)}
                  className="bg-zinc-800 border-zinc-700 text-sm h-7 flex-1"
                  autoFocus
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleConfirmRename();
                    if (e.key === 'Escape') setRenamingId(null);
                  }}
                />
                <button onClick={handleConfirmRename} className="p-1 text-emerald-400 hover:text-emerald-300" title="确认">
                  <Check className="w-3.5 h-3.5" />
                </button>
                <button onClick={() => setRenamingId(null)} className="p-1 text-zinc-500 hover:text-zinc-300" title="取消">
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            ) : (
              <select
                value={currentSessionId ?? ''}
                onChange={handleSessionChange}
                className="w-full bg-zinc-900 text-zinc-200 text-sm px-3 py-2.5 border-0 outline-none cursor-pointer appearance-none"
                style={{ backgroundImage: 'url("data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' width=\'12\' height=\'12\' viewBox=\'0 0 24 24\' fill=\'none\' stroke=\'%2371717a\' stroke-width=\'2\'%3E%3Cpath d=\'M6 9l6 6 6-6\'/%3E%3C/svg%3E")', backgroundRepeat: 'no-repeat', backgroundPosition: 'right 8px center' }}
              >
                {!currentSessionId && <option value="">新会话</option>}
                {sessions.map(s => (
                  <option key={s.session_id} value={s.session_id}>
                    {s.title || '未命名会话'} — {formatSessionDate(s.created_at)}
                  </option>
                ))}
                <option value="__new__">+ 新建会话</option>
              </select>
            )}
          </div>

          {sessionsLoading && (
            <div className="flex items-center gap-2 text-zinc-500 text-xs">
              <Loader2 className="w-3 h-3 animate-spin" /> 加载会话列表...
            </div>
          )}

          {!sessionsLoading && sessions.length > 0 && (
            <div className="text-xs text-zinc-500">
              共 {sessions.length} 个会话
            </div>
          )}
        </div>

        {/* ── Section 2: 当前上下文 ── */}
        <div className="space-y-2">
          <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
            <Paperclip className="w-4 h-4" /> 当前上下文
          </h3>
          <div className="bg-zinc-900 rounded-lg p-3 border border-zinc-800 text-sm text-zinc-300">
            {injectedFiles.length === 0 ? (
              <p className="text-zinc-500 text-xs">暂无注入文件</p>
            ) : (
              <div className="space-y-1.5">
                {injectedFiles.map(f => (
                  <div key={f.id} className="flex items-center gap-2">
                    <FileText className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                    <span className="text-xs truncate flex-1">{f.name}</span>
                    {f.size != null && <span className="text-[10px] text-zinc-600 shrink-0">{formatSize(f.size)}</span>}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* ── Section 3: 资源使用情况 ── */}
        <div className="space-y-2">
          <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
            <Activity className="w-4 h-4" /> 资源使用情况
          </h3>
          <div className="bg-zinc-900 rounded-lg p-3 border border-zinc-800 text-sm text-zinc-300 space-y-3">
            {/* 当前模型 */}
            {usage?.model && (
              <div className="flex items-center justify-between text-xs">
                <span className="text-zinc-500">模型</span>
                <span className="text-indigo-400 font-mono">{formatModelName(usage.model)}</span>
              </div>
            )}
            {/* 上下文窗口占用 */}
            <div>
              <div className="flex justify-between mb-1 text-xs">
                <span>上下文占用</span>
                <span className="text-indigo-400">{usage ? `${formatTokens(contextTokens)} / 200K` : '—'}</span>
              </div>
              <div className="h-1.5 bg-zinc-800 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${contextPct > 80 ? 'bg-amber-500' : ''}`}
                  style={{ width: `${contextPct}%`, ...(contextPct <= 80 ? { background: 'linear-gradient(90deg, #4d6cf8, #7b93ff)' } : {}) }}
                />
              </div>
            </div>
            {/* 输入/输出/费用明细 */}
            {usage && (
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-500">
                <span>输入: {formatTokens(usage.inputTokens)}</span>
                <span>输出: {formatTokens(usage.outputTokens)}</span>
                {usage.costUsd > 0 && <span className="text-amber-400">${usage.costUsd.toFixed(4)}</span>}
              </div>
            )}
            {/* 注入文件数量 */}
            <div className="flex items-center gap-2 text-xs">
              <div className={`w-2 h-2 rounded-full ${injectedFiles.length > 0 ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-600'}`} />
              <span>已注入 {injectedFiles.length} 个文件</span>
            </div>
          </div>
        </div>

      </div>
    </ScrollArea>
  );
}
