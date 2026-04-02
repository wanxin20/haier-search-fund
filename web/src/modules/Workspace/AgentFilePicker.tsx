import { useState, useMemo, useCallback, useRef, useEffect } from 'react';
import { Search, FileText, Loader2, FolderOpen, ChevronLeft, ChevronRight, Folder } from 'lucide-react';
import { getFiles, type FileInfo } from '../../lib/api';
import { formatSize } from '../../lib/utils';

/** 可预览的文本文件扩展名 */
const TEXT_EXTENSIONS = /\.(md|mdx|txt|csv|tsv|json|yaml|yml|toml|xml|html|css|scss|sql|py|js|ts|tsx|jsx|sh|bash|go|rs|java|kt|rb|php|c|cpp|h|cs|swift|r|lua|dart|log|env|ini|cfg|conf|docx|pdf)$/i;

function isTextFile(name: string): boolean {
  return TEXT_EXTENSIONS.test(name);
}

export interface AgentFilePickerProps {
  pinnedIds: Set<string>;
  onPick: (file: FileInfo) => void;
  onClose: () => void;
}

export function AgentFilePicker({ pinnedIds, onPick, onClose }: AgentFilePickerProps) {
  const [files, setFiles] = useState<FileInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [currentPath, setCurrentPath] = useState('');
  const reqId = useRef(0);

  // 加载当前目录
  useEffect(() => {
    const id = ++reqId.current;
    setLoading(true);
    setError(null);
    getFiles(currentPath)
      .then((items) => {
        if (id !== reqId.current) return;
        // 目录排前面，文件排后面
        items.sort((a, b) => {
          if (a.is_dir !== b.is_dir) return a.is_dir ? -1 : 1;
          return a.name.localeCompare(b.name);
        });
        setFiles(items);
      })
      .catch((e) => {
        if (id !== reqId.current) return;
        setError(e instanceof Error ? e.message : '加载失败');
      })
      .finally(() => {
        if (id === reqId.current) setLoading(false);
      });
  }, [currentPath]);

  const filtered = useMemo(() => {
    if (!search.trim()) return files;
    const q = search.toLowerCase();
    return files.filter((f) => f.name.toLowerCase().includes(q));
  }, [files, search]);

  const navigateTo = useCallback((dir: FileInfo) => {
    setCurrentPath(dir.path);
    setSearch('');
  }, []);

  const navigateUp = useCallback(() => {
    const parts = currentPath.split('/').filter(Boolean);
    parts.pop();
    setCurrentPath(parts.join('/'));
    setSearch('');
  }, [currentPath]);

  return (
    <>
      {/* 点击外部关闭 */}
      <div className="fixed inset-0 z-40" onClick={onClose} />
      {/* 下拉面板 */}
      <div className="absolute right-0 top-full mt-2 w-80 max-h-96 bg-white rounded-xl overflow-hidden z-50 glass-popover">
        {/* 路径导航 */}
        <div className="px-3 py-2 flex items-center gap-1 text-[10px] text-zinc-500" style={{ borderBottom: '1px solid rgba(77,108,248,0.08)' }}>
          <button
            onClick={() => { setCurrentPath(''); setSearch(''); }}
            className="hover:text-indigo-400 transition-colors font-medium"
          >
            工作目录
          </button>
          {currentPath && currentPath.split('/').filter(Boolean).map((seg, i, arr) => (
            <span key={i} className="flex items-center gap-1">
              <span className="text-zinc-400">/</span>
              <button
                onClick={() => setCurrentPath(arr.slice(0, i + 1).join('/'))}
                className="hover:text-indigo-400 transition-colors truncate max-w-[80px]"
                title={seg}
              >
                {seg}
              </button>
            </span>
          ))}
        </div>
        {/* 搜索框 */}
        <div className="p-2" style={{ borderBottom: '1px solid rgba(77,108,248,0.06)' }}>
          <div className="relative">
            <Search className="absolute left-2 top-2 h-3.5 w-3.5 text-zinc-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="搜索文件..."
              className="w-full pl-7 pr-2 py-1.5 bg-zinc-50 rounded-md text-xs text-zinc-700 placeholder:text-zinc-400 focus:outline-none focus:ring-1 focus:ring-indigo-400"
              style={{ border: '1px solid rgba(77,108,248,0.1)' }}
              autoFocus
            />
          </div>
        </div>
        {/* 文件列表 */}
        <div className="overflow-y-auto max-h-64 p-1">
          {/* 返回上级 */}
          {currentPath && !loading && (
            <button
              onClick={navigateUp}
              className="w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-left text-xs hover:bg-indigo-500/5 transition-colors text-zinc-500"
            >
              <ChevronLeft className="w-3 h-3" />
              <span>返回上级</span>
            </button>
          )}
          {loading ? (
            <div className="flex items-center justify-center py-6 text-zinc-400 text-xs">
              <Loader2 className="w-4 h-4 animate-spin mr-1.5" /> 加载中...
            </div>
          ) : error ? (
            <div className="text-center py-6 text-red-400 text-xs">{error}</div>
          ) : filtered.length === 0 ? (
            <div className="text-center py-6 text-zinc-400 text-xs">
              <FolderOpen className="w-6 h-6 mx-auto mb-2 text-zinc-300" />
              {files.length === 0 ? '目录为空' : '无匹配文件'}
            </div>
          ) : (
            filtered.map((f) => {
              if (f.is_dir) {
                return (
                  <button
                    key={f.path}
                    onClick={() => navigateTo(f)}
                    className="w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-left text-xs hover:bg-indigo-500/5 transition-colors"
                  >
                    <Folder className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
                    <span className="text-zinc-700 truncate flex-1">{f.name}</span>
                    <ChevronRight className="w-3 h-3 text-zinc-400 shrink-0" />
                  </button>
                );
              }
              const alreadyPinned = pinnedIds.has(f.path);
              const canPreview = isTextFile(f.name);
              return (
                <button
                  key={f.path}
                  onClick={() => canPreview && !alreadyPinned && onPick(f)}
                  disabled={alreadyPinned || !canPreview}
                  className="w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-left text-xs hover:bg-indigo-500/5 transition-colors disabled:opacity-40"
                >
                  <FileText className="w-3.5 h-3.5 text-zinc-400 shrink-0" />
                  <span className="text-zinc-600 truncate flex-1">{f.name}</span>
                  {f.size != null && (
                    <span className="text-[10px] text-zinc-400 shrink-0">{formatSize(f.size)}</span>
                  )}
                  {alreadyPinned && <span className="text-[10px] text-emerald-500 shrink-0">已添加</span>}
                </button>
              );
            })
          )}
        </div>
      </div>
    </>
  );
}
