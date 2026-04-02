import { useState, useMemo, useCallback, useEffect, memo } from 'react';
import { BarChart3, LayoutGrid, Plus, X, ChevronLeft, ChevronRight } from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Badge } from '../../components/ui/badge';
import { type ChatMessage, type ArtifactEvent } from '../../hooks/useAgent';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';
import { FileView } from '../../components/artifact/FileView';
import { readFile, type FileInfo } from '../../lib/api';
import { AgentFilePicker } from './AgentFilePicker';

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

/** 产物项的标签名 */
function artifactLabel(a: ArtifactEvent): string {
  if (a.artifact_type === 'file') {
    const name = a.data?.file_name ?? a.data?.file_path;
    return typeof name === 'string' ? name : '文件';
  }
  if (a.artifact_type === 'echarts') return '图表';
  if (a.artifact_type === 'mermaid') return '流程图';
  if (a.artifact_type === 'table') return '表格';
  return a.artifact_type;
}

export const RightPane = memo(function RightPane({ messages, projectId }: RightPaneProps) {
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

  // 当前选中的产物 Tab 索引
  const [activeArtifact, setActiveArtifact] = useState(0);
  // 产物数量变化时自动切到最新
  useEffect(() => {
    if (artifacts.length > 0) setActiveArtifact(artifacts.length - 1);
  }, [artifacts.length]);

  // 手动选择的文件
  const [pinnedFiles, setPinnedFiles] = useState<PinnedFile[]>([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const pinnedIds = useMemo(() => new Set(pinnedFiles.map((f) => f.id)), [pinnedFiles]);

  const removePinned = useCallback((id: string) => {
    setPinnedFiles((prev) => prev.filter((f) => f.id !== id));
  }, []);

  const handlePickFile = useCallback(async (file: FileInfo) => {
    setPickerOpen(false);
    setDownloadError(null);
    try {
      const result = await readFile(file.path);
      setPinnedFiles((prev) => {
        if (prev.some((f) => f.id === file.path)) return prev;
        return [...prev, { id: file.path, name: file.name, content: result.content, mimeType: null }];
      });
    } catch {
      setDownloadError(`${file.name} 读取失败`);
      setTimeout(() => setDownloadError(null), 3000);
    }
  }, []);

  const totalCount = artifacts.length + pinnedFiles.length;
  const isEmpty = totalCount === 0 && !downloadError;

  // 当前显示的产物（安全索引）
  const safeIdx = Math.min(activeArtifact, artifacts.length - 1);
  const currentArtifact = artifacts.length > 0 ? artifacts[safeIdx] : null;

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
        <div className="relative">
          <button
            onClick={() => setPickerOpen(!pickerOpen)}
            className="p-1.5 rounded-md text-zinc-400 hover:text-indigo-400 hover:bg-indigo-500/10 transition-colors"
            title="浏览 Agent 工作目录文件"
          >
            <Plus className="w-4 h-4" />
          </button>
          {pickerOpen && (
            <AgentFilePicker
              pinnedIds={pinnedIds}
              onPick={handlePickFile}
              onClose={() => setPickerOpen(false)}
            />
          )}
        </div>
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
              点击右上角 + 浏览 Agent 工作目录，或让 Agent 生成内容
            </p>
          </div>
        </div>
      ) : (
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* ── 产物 Tab 栏 ── */}
          {artifacts.length > 1 && (
            <div className="shrink-0 px-4 pt-3 pb-1">
              <div className="flex items-center gap-1">
                {/* 左箭头（当 Tab 较多时可滚动） */}
                <button
                  onClick={() => setActiveArtifact(Math.max(0, safeIdx - 1))}
                  disabled={safeIdx === 0}
                  className="p-0.5 rounded text-zinc-500 hover:text-zinc-300 disabled:opacity-30 shrink-0"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                </button>

                <div className="flex-1 flex gap-1 overflow-x-auto scrollbar-hide">
                  {artifacts.map((item, i) => (
                    <button
                      key={i}
                      onClick={() => setActiveArtifact(i)}
                      className={`shrink-0 px-2.5 py-1 rounded-md text-[11px] font-medium transition-all truncate max-w-[120px] ${
                        i === safeIdx
                          ? 'bg-indigo-500/15 text-indigo-400'
                          : 'text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800/30'
                      }`}
                      title={artifactLabel(item.artifact)}
                    >
                      {artifactLabel(item.artifact)}
                    </button>
                  ))}
                </div>

                {/* 右箭头 */}
                <button
                  onClick={() => setActiveArtifact(Math.min(artifacts.length - 1, safeIdx + 1))}
                  disabled={safeIdx === artifacts.length - 1}
                  className="p-0.5 rounded text-zinc-500 hover:text-zinc-300 disabled:opacity-30 shrink-0"
                >
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
              {/* 页码指示 */}
              <div className="text-center text-[10px] text-zinc-600 mt-1">
                {safeIdx + 1} / {artifacts.length}
              </div>
            </div>
          )}

          <ScrollArea className="flex-1">
            <div className="space-y-4 p-4">
              {/* 当前产物（Tab 切换显示单个） */}
              {currentArtifact && (
                <div className="space-y-2">
                  <div className="flex items-center gap-2 text-xs text-zinc-500">
                    <Badge variant="outline" className="text-[10px] text-indigo-400 border-indigo-500/30">
                      {currentArtifact.artifact.artifact_type}
                    </Badge>
                    <span>对话轮次 #{currentArtifact.turnIndex + 1}</span>
                  </div>
                  <ArtifactRenderer artifact={currentArtifact.artifact} />
                </div>
              )}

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
            </div>
          </ScrollArea>
        </div>
      )}
    </div>
  );
});

