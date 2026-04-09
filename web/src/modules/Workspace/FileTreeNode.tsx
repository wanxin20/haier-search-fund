import React, { useState } from 'react';
import { FileText, Folder, FolderOpen, FolderPlus, Upload, Trash2, Zap, Loader2, Paperclip, ChevronRight, ChevronDown, Share2, Lock } from 'lucide-react';
import type { VFSNode } from '../../lib/cloud-api';
import type { InjectedFile } from './Workspace';
import { formatSize } from '../../lib/utils';

export const VFS_DRAG_TYPE = 'application/x-vfs-file';

export type VfsDragPayload = InjectedFile;

export function parseVfsDrag(dt: DataTransfer): VfsDragPayload | null {
  const raw = dt.getData(VFS_DRAG_TYPE);
  if (!raw) return null;
  try { return JSON.parse(raw) as VfsDragPayload; } catch { return null; }
}

const INDEXABLE = new Set(['.pdf', '.docx', '.xlsx', '.pptx', '.txt', '.md', '.csv']);

export function FileTreeNode({
  node, depth, childrenMap, expanded, indexing, uploading, matchesSearch,
  onToggle, onIndex, onInject, onDelete, onUploadToDir, onDropToDir, onShare, onCreateSubDir, onMoveToDir,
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
  onShare?: (fileId: string, name: string) => void;
  onCreateSubDir?: (parentId: string) => void;
  onMoveToDir?: (fileId: string, targetDirId: string) => void;
}) {
  const isDir = node.type === 'directory';
  const isExpanded = expanded.has(node.id);
  const children = childrenMap.get(node.id);
  const ext = node.name.includes('.') ? '.' + node.name.split('.').pop()!.toLowerCase() : '';
  const canIndex = !isDir && INDEXABLE.has(ext);
  const isIndexing = indexing === node.id;
  const isPersonal = node.visibility === 'personal';
  const canShare = isPersonal && !node.shared_file_id;

  const [dirDragOver, setDirDragOver] = useState(false);

  return (
    <div role="treeitem">
      <div
        className={`group flex items-center gap-0.5 py-1 rounded-md ${
          dirDragOver ? 'bg-indigo-500/20 ring-1 ring-indigo-500/50' : 'hover:bg-zinc-800/50'
        } ${!isDir ? 'cursor-grab active:cursor-grabbing' : ''}`}
        style={{ paddingLeft: `${depth * 12 + 8}px`, paddingRight: '4px' }}
        draggable={!isDir}
        onDragStart={!isDir ? (e: React.DragEvent) => {
          e.dataTransfer.setData(VFS_DRAG_TYPE, JSON.stringify({ id: node.id, name: node.name, path: node.path, size: node.size }));
          e.dataTransfer.effectAllowed = 'copy';
        } : undefined}
        onDragOver={isDir ? (e) => { e.preventDefault(); e.stopPropagation(); setDirDragOver(true); } : undefined}
        onDragLeave={isDir ? (e) => { e.stopPropagation(); setDirDragOver(false); } : undefined}
        onDrop={isDir ? (e) => {
          e.preventDefault(); e.stopPropagation(); setDirDragOver(false);
          const payload = parseVfsDrag(e.dataTransfer);
          if (payload && onMoveToDir) {
            onMoveToDir(payload.id, node.id);
          } else if (e.dataTransfer.files.length > 0) {
            onDropToDir(node.id, e.dataTransfer.files);
          }
        } : undefined}
      >
        {isDir && (
          <button onClick={() => onToggle(node.id)} className="p-0.5 shrink-0 text-zinc-500 hover:text-zinc-300">
            {isExpanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
          </button>
        )}

        <button
          onClick={() => isDir ? onToggle(node.id) : onInject(node)}
          className={`flex items-center gap-1.5 flex-1 min-w-0 text-left ${!isDir ? 'cursor-grab active:cursor-grabbing' : ''}`}
        >
          {isDir ? (
            isExpanded ? <FolderOpen className="w-4 h-4 text-amber-400 shrink-0" /> : <Folder className="w-4 h-4 text-amber-400 shrink-0" />
          ) : (
            <FileText className="w-4 h-4 text-zinc-400 shrink-0" />
          )}
          <span className="text-sm text-zinc-300 truncate">{node.name}</span>
          {!isDir && node.size != null && <span className="text-[10px] text-zinc-500 shrink-0">{formatSize(node.size)}</span>}
          {!isDir && isPersonal && <span title="个人文件"><Lock className="w-3 h-3 text-amber-500/60 shrink-0" /></span>}
          {!isDir && node.shared_file_id && <span title="已共享到项目"><Share2 className="w-3 h-3 text-emerald-500/60 shrink-0" /></span>}
        </button>

        <div className="flex gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity shrink-0">
          {isDir && onCreateSubDir && (
            <button onClick={() => onCreateSubDir(node.id)} className="p-1 rounded text-zinc-500 hover:text-amber-400 hover:bg-amber-500/10" title="新建子文件夹">
              <FolderPlus className="w-3.5 h-3.5" />
            </button>
          )}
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
          {!isDir && canShare && onShare && (
            <button onClick={() => onShare(node.id, node.name)} className="p-1 rounded text-zinc-500 hover:text-blue-400 hover:bg-blue-500/10" title="共享到项目">
              <Share2 className="w-3.5 h-3.5" />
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
              onShare={onShare}
              onCreateSubDir={onCreateSubDir}
              onMoveToDir={onMoveToDir}
            />
          ))}
          {(!children || children.length === 0) && (
            <div style={{ paddingLeft: `${(depth + 1) * 12 + 8}px` }} className="text-xs text-zinc-600 py-1">
              {dirDragOver ? '松开以上传到此目录' : '空目录'}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
