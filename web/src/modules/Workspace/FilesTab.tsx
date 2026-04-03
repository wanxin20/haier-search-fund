import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { Folder, Search, RefreshCw, AlertCircle, Upload, Loader2, Plus, Lock, FolderOpen, FolderPlus } from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { getFileTree, createDirectory, uploadFileVFS, deleteFileVFS, indexFileVFS, shareFileToProject, moveFileVFS, type VFSNode } from '../../lib/cloud-api';
import { useToast } from '../../hooks/useToast';
import { useConfirm } from '../../components/ConfirmDialog';
import { useProjectContext } from '../../contexts/ProjectContext';
import type { InjectedFile } from './Workspace';
import { FileTreeNode, parseVfsDrag } from './FileTreeNode';

/** 从扁平 VFSNode[] 构建 parent_id → children 的映射 */
function buildChildrenMap(nodes: VFSNode[]): Map<string | null, VFSNode[]> {
  const map = new Map<string | null, VFSNode[]>();
  for (const n of nodes) {
    const key = n.parent_id;
    const arr = map.get(key);
    if (arr) arr.push(n);
    else map.set(key, [n]);
  }
  for (const arr of map.values()) {
    arr.sort((a, b) => {
      if (a.type !== b.type) return a.type === 'directory' ? -1 : 1;
      return a.name.localeCompare(b.name);
    });
  }
  return map;
}

export function FilesTab({ onInjectFile }: { onInjectFile: (file: InjectedFile) => void }) {
  const { activeProject } = useProjectContext();
  const projectId = activeProject?.id ?? '';

  const [fileView, setFileView] = useState<'project' | 'personal'>('project');
  const [nodes, setNodes] = useState<VFSNode[]>([]);
  const filteredNodes = useMemo(() => {
    return nodes.filter(n => {
      if (n.type === 'directory') return true;
      return fileView === 'personal' ? n.visibility === 'personal' : n.visibility !== 'personal';
    });
  }, [nodes, fileView]);
  const childrenMap = useMemo(() => buildChildrenMap(filteredNodes), [filteredNodes]);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [indexing, setIndexing] = useState<string | null>(null);
  const [creatingDir, setCreatingDir] = useState(false);
  const [newDirName, setNewDirName] = useState('');
  const [creatingSubDirParent, setCreatingSubDirParent] = useState<string | null>(null);
  const [subDirName, setSubDirName] = useState('');
  const toast = useToast();
  const confirm = useConfirm();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const nodesRef = useRef(nodes);
  nodesRef.current = nodes;

  const showToast = toast.show;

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

  const handleRefresh = useCallback(async () => {
    setError(null);
    await loadTree();
  }, [loadTree]);

  const toggleDir = useCallback((nodeId: string) => {
    setExpanded(prev => {
      const next = new Set(prev);
      if (next.has(nodeId)) next.delete(nodeId);
      else next.add(nodeId);
      return next;
    });
  }, []);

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
          await uploadFileVFS(projectId, fileList[i], directoryId, (pct) => setUploadProgress(pct), fileView);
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
  }, [projectId, fileView, showToast, loadTree]);

  const handleUploadToDir = useCallback((dirId: string) => {
    uploadTargetDirRef.current = dirId;
    setExpanded(prev => new Set(prev).add(dirId));
    fileInputRef.current?.click();
  }, []);

  const onFileInputChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    handleUpload(e.target.files, uploadTargetDirRef.current);
  }, [handleUpload]);

  const handleIndex = useCallback(async (fileId: string) => {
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
  }, [projectId, showToast]);

  const handleDelete = useCallback(async (fileId: string, name: string) => {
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
      setNodes(prev => prev.filter(n => n.id !== fileId));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '删除失败');
    }
  }, [confirm, showToast]);

  const handleInject = useCallback((node: VFSNode) => {
    onInjectFile({ id: node.id, name: node.name, path: node.path, size: node.size });
    showToast(`已引用 ${node.name}`);
  }, [onInjectFile, showToast]);

  const handleShare = useCallback(async (fileId: string, name: string) => {
    try {
      await shareFileToProject(fileId);
      showToast(`已将「${name}」共享到项目`);
      await loadTree();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '共享失败');
    }
  }, [showToast, loadTree]);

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

  const handleStartCreateSubDir = useCallback((parentId: string) => {
    setCreatingSubDirParent(parentId);
    setSubDirName('');
    setExpanded(prev => new Set(prev).add(parentId));
  }, []);

  const handleConfirmSubDir = useCallback(async () => {
    if (!subDirName.trim() || !projectId || !creatingSubDirParent) return;
    try {
      await createDirectory(projectId, subDirName.trim(), creatingSubDirParent);
      showToast(`已创建子文件夹「${subDirName.trim()}」`);
      setCreatingSubDirParent(null);
      setSubDirName('');
      await loadTree();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '创建失败');
    }
  }, [subDirName, projectId, creatingSubDirParent, showToast, loadTree]);

  const handleMoveToDir = useCallback(async (fileId: string, targetDirId: string | null) => {
    const file = nodesRef.current.find(n => n.id === fileId);
    if (file && file.parent_id === targetDirId) return;

    try {
      await moveFileVFS(fileId, targetDirId);
      showToast('文件已移动');
      await loadTree();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '移动失败');
    }
  }, [showToast, loadTree]);

  const handleDropToDir = useCallback((dirId: string | null, files: FileList) => {
    handleUpload(files, dirId ?? undefined);
    if (dirId) setExpanded(prev => new Set(prev).add(dirId));
  }, [handleUpload]);

  const [dragOver, setDragOver] = useState(false);
  const onDragOver = useCallback((e: React.DragEvent) => { e.preventDefault(); setDragOver(true); }, []);
  const onDragLeave = useCallback(() => setDragOver(false), []);
  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const payload = parseVfsDrag(e.dataTransfer);
    if (payload) {
      handleMoveToDir(payload.id, null);
      return;
    }
    handleUpload(e.dataTransfer.files);
  }, [handleUpload, handleMoveToDir]);

  const matchesSearch = useCallback((name: string) => {
    if (!search) return true;
    return name.toLowerCase().includes(search.toLowerCase());
  }, [search]);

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

      {/* 项目文件 / 我的文件 切换 */}
      <div className="flex gap-1 mb-3 shrink-0 bg-zinc-900 rounded-lg p-0.5 border border-zinc-800">
        <button
          onClick={() => setFileView('project')}
          className={`flex-1 flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
            fileView === 'project' ? 'bg-zinc-800 text-zinc-100' : 'text-zinc-500 hover:text-zinc-300'
          }`}
        >
          <FolderOpen className="w-3.5 h-3.5" /> 项目文件
        </button>
        <button
          onClick={() => setFileView('personal')}
          className={`flex-1 flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
            fileView === 'personal' ? 'bg-zinc-800 text-zinc-100' : 'text-zinc-500 hover:text-zinc-300'
          }`}
        >
          <Lock className="w-3.5 h-3.5" /> 我的文件
        </button>
      </div>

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

      {toast.message && (
        <div className="mb-2 px-3 py-1.5 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400 shrink-0">
          {toast.message}
        </div>
      )}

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

      <ScrollArea className="flex-1 -mx-2 px-2">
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
              onShare={fileView === 'personal' ? handleShare : undefined}
              onCreateSubDir={handleStartCreateSubDir}
              onMoveToDir={handleMoveToDir}
            />
          ))}

          {/* 子文件夹创建内联输入框 */}
          {creatingSubDirParent && (
            <div className="flex gap-1.5 mt-1 mb-1 items-center" style={{ paddingLeft: '24px' }}>
              <FolderPlus className="w-3.5 h-3.5 text-amber-400 shrink-0" />
              <Input
                placeholder="子文件夹名称"
                value={subDirName}
                onChange={(e) => setSubDirName((e.target as HTMLInputElement).value)}
                onKeyDown={(e) => { if (e.key === 'Enter') handleConfirmSubDir(); if (e.key === 'Escape') setCreatingSubDirParent(null); }}
                className="bg-zinc-900 border-zinc-800 text-sm h-7 flex-1"
                autoFocus
              />
              <Button size="sm" className="h-7 text-xs bg-indigo-600 hover:bg-indigo-700" onClick={handleConfirmSubDir}>创建</Button>
              <Button variant="ghost" size="sm" className="h-7 text-xs" onClick={() => setCreatingSubDirParent(null)}>取消</Button>
            </div>
          )}
        </div>
      </ScrollArea>
    </div>
  );
}
