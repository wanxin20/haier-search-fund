import { useState, useMemo, useCallback, useRef, useEffect } from 'react';
import { BarChart3, LayoutGrid, Plus, X, Search, FileText, Loader2, FolderOpen } from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Badge } from '../../components/ui/badge';
import { type ChatMessage, type ArtifactEvent } from '../../hooks/useAgent';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';
import { FileView } from '../../components/artifact/FileView';
import { getFileTree, downloadFileVFS, type VFSNode } from '../../lib/cloud-api';

// ── 手动选择的文件 ──

interface PinnedFile {
  id: string;
  name: string;
  content: string;
  mimeType: string | null;
}

interface RightPaneProps {
  messages: ChatMessage[];
  projectId?: string;
}

export function RightPane({ messages, projectId }: RightPaneProps) {
  // 对话产物（自动生成）
  const artifacts = useMemo(() => {
    const all: { artifact: ArtifactEvent; turnIndex: number }[] = [];
    messages.forEach((msg, i) => {
      if (msg.role === 'assistant' && msg.artifacts) {
        msg.artifacts.forEach((a) => all.push({ artifact: a, turnIndex: i }));
      }
    });
    return all;
  }, [messages]);

  // 手动选择的文件
  const [pinnedFiles, setPinnedFiles] = useState<PinnedFile[]>([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const pinnedIds = useMemo(() => new Set(pinnedFiles.map((f) => f.id)), [pinnedFiles]);

  const removePinned = useCallback((id: string) => {
    setPinnedFiles((prev) => prev.filter((f) => f.id !== id));
  }, []);

  const handlePickFile = useCallback(async (node: VFSNode) => {
    setPickerOpen(false);
    setDownloadError(null);
    try {
      const blob = await downloadFileVFS(node.id);
      const text = await blob.text();
      setPinnedFiles((prev) => {
        if (prev.some((f) => f.id === node.id)) return prev;
        return [...prev, { id: node.id, name: node.name, content: text, mimeType: node.mime_type }];
      });
    } catch (e) {
      setDownloadError(`${node.name} 下载失败`);
      setTimeout(() => setDownloadError(null), 3000);
    }
  }, []);

  const totalCount = artifacts.length + pinnedFiles.length;
  const isEmpty = totalCount === 0 && !downloadError;

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden">
      {/* 标题栏 */}
      <div className="p-4 shrink-0 flex items-center justify-between" style={{ boxShadow: '0 1px 3px rgba(77,108,248,0.06)' }}>
        <h2 className="text-lg font-semibold text-zinc-100 flex items-center gap-2">
          <LayoutGrid className="w-5 h-5 text-indigo-400" />
          产物
          {totalCount > 0 && (
            <Badge variant="secondary" className="text-[10px] bg-indigo-500/10 text-indigo-400">
              {totalCount}
            </Badge>
          )}
        </h2>
        {/* 添加文件按钮 */}
        {projectId && (
          <div className="relative">
            <button
              onClick={() => setPickerOpen(!pickerOpen)}
              className="p-1.5 rounded-md text-zinc-400 hover:text-indigo-400 hover:bg-indigo-500/10 transition-colors"
              title="选择文件"
            >
              <Plus className="w-4 h-4" />
            </button>
            {pickerOpen && (
              <FilePicker
                projectId={projectId}
                pinnedIds={pinnedIds}
                onPick={handlePickFile}
                onClose={() => setPickerOpen(false)}
              />
            )}
          </div>
        )}
      </div>

      {/* 下载错误提示 */}
      {downloadError && (
        <div className="mx-4 mt-3 px-3 py-2 rounded-md bg-red-500/10 border border-red-500/20 text-xs text-red-400">
          {downloadError}
        </div>
      )}

      {/* 内容区 */}
      {isEmpty ? (
        <div className="flex-1 flex items-center justify-center p-4">
          <div className="text-center text-zinc-500">
            <BarChart3 className="w-10 h-10 mx-auto mb-3 text-zinc-700" />
            <p className="text-sm">对话中产生的图表和文档将显示在这里</p>
            <p className="text-xs mt-1 text-zinc-600">
              {projectId ? '点击右上角 + 选择文件预览，或让 Agent 生成内容' : '让 Agent 生成图表或分析数据试试'}
            </p>
          </div>
        </div>
      ) : (
        <ScrollArea className="flex-1">
          <div className="space-y-4 p-4">
            {/* 手动选择的文件 */}
            {pinnedFiles.map((f) => (
              <div key={`pin-${f.id}`} className="space-y-2">
                <div className="flex items-center justify-between text-xs text-zinc-500">
                  <div className="flex items-center gap-2">
                    <Badge variant="outline" className="text-[10px] text-emerald-400 border-emerald-500/30">
                      文件
                    </Badge>
                    <span className="truncate">{f.name}</span>
                  </div>
                  <button
                    onClick={() => removePinned(f.id)}
                    className="p-0.5 rounded text-zinc-600 hover:text-red-400 transition-colors shrink-0"
                    title="移除"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
                <FileView
                  fileName={f.name}
                  content={f.content}
                  mimeType={f.mimeType ?? undefined}
                />
              </div>
            ))}
            {/* 对话自动生成的产物 */}
            {artifacts.map((item, i) => (
              <div key={`art-${i}`} className="space-y-2">
                <div className="flex items-center gap-2 text-xs text-zinc-500">
                  <Badge variant="outline" className="text-[10px] text-indigo-400 border-indigo-500/30">
                    {item.artifact.artifact_type}
                  </Badge>
                  <span>对话轮次 #{item.turnIndex + 1}</span>
                </div>
                <ArtifactRenderer artifact={item.artifact} />
              </div>
            ))}
          </div>
        </ScrollArea>
      )}
    </div>
  );
}

// ── 文件选择器下拉面板 ──

interface FilePickerProps {
  projectId: string;
  pinnedIds: Set<string>;
  onPick: (node: VFSNode) => void;
  onClose: () => void;
}

/** 可预览的文本文件 MIME 前缀和扩展名 */
const TEXT_MIME_PREFIXES = ['text/', 'application/json', 'application/xml', 'application/yaml', 'application/x-yaml', 'application/javascript', 'application/typescript'];
const TEXT_EXTENSIONS = /\.(md|mdx|txt|csv|tsv|json|yaml|yml|toml|xml|html|css|scss|sql|py|js|ts|tsx|jsx|sh|bash|go|rs|java|kt|rb|php|c|cpp|h|cs|swift|r|lua|dart|log|env|ini|cfg|conf)$/i;

function isTextFile(node: VFSNode): boolean {
  if (node.mime_type && TEXT_MIME_PREFIXES.some((p) => node.mime_type!.startsWith(p))) return true;
  return TEXT_EXTENSIONS.test(node.name);
}

function FilePicker({ projectId, pinnedIds, onPick, onClose }: FilePickerProps) {
  const [files, setFiles] = useState<VFSNode[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const reqId = useRef(0);

  useEffect(() => {
    const id = ++reqId.current;
    setLoading(true);
    setError(null);
    getFileTree(projectId)
      .then((tree) => {
        if (id !== reqId.current) return;
        setFiles(tree.filter((n) => n.type === 'file' && isTextFile(n)));
      })
      .catch((e) => {
        if (id !== reqId.current) return;
        setError(e instanceof Error ? e.message : '加载失败');
      })
      .finally(() => {
        if (id === reqId.current) setLoading(false);
      });
  }, [projectId]);

  const filtered = useMemo(() => {
    if (!search.trim()) return files;
    const q = search.toLowerCase();
    return files.filter((f) => f.name.toLowerCase().includes(q));
  }, [files, search]);

  return (
    <>
      {/* 点击外部关闭 */}
      <div className="fixed inset-0 z-40" onClick={onClose} />
      {/* 下拉面板 */}
      <div className="absolute right-0 top-full mt-2 w-72 max-h-80 bg-zinc-900 border border-zinc-700 rounded-lg shadow-xl overflow-hidden z-50">
        {/* 搜索框 */}
        <div className="p-2 border-b border-zinc-800">
          <div className="relative">
            <Search className="absolute left-2 top-2 h-3.5 w-3.5 text-zinc-500" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="搜索文件..."
              className="w-full pl-7 pr-2 py-1.5 bg-zinc-800 border border-zinc-700 rounded-md text-xs text-zinc-200 placeholder:text-zinc-500 focus:outline-none focus:border-indigo-500"
              autoFocus
            />
          </div>
        </div>
        {/* 文件列表 */}
        <div className="overflow-y-auto max-h-60 p-1">
          {loading ? (
            <div className="flex items-center justify-center py-6 text-zinc-500 text-xs">
              <Loader2 className="w-4 h-4 animate-spin mr-1.5" /> 加载中...
            </div>
          ) : error ? (
            <div className="text-center py-6 text-red-400 text-xs">{error}</div>
          ) : filtered.length === 0 ? (
            <div className="text-center py-6 text-zinc-500 text-xs">
              <FolderOpen className="w-6 h-6 mx-auto mb-2 text-zinc-700" />
              {files.length === 0 ? '项目暂无文件' : '无匹配文件'}
            </div>
          ) : (
            filtered.map((f) => {
              const alreadyPinned = pinnedIds.has(f.id);
              return (
                <button
                  key={f.id}
                  onClick={() => !alreadyPinned && onPick(f)}
                  disabled={alreadyPinned}
                  className="w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-left text-xs hover:bg-zinc-800 transition-colors disabled:opacity-40"
                >
                  <FileText className="w-3.5 h-3.5 text-zinc-500 shrink-0" />
                  <span className="text-zinc-300 truncate flex-1">{f.name}</span>
                  {f.size != null && (
                    <span className="text-[10px] text-zinc-600 shrink-0">{formatSize(f.size)}</span>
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

/** 格式化文件大小 */
function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes}B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)}KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)}MB`;
}
