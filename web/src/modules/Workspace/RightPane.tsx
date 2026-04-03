import { useState, useMemo, useCallback, useEffect, useRef, memo } from 'react';
import {
  BarChart3, FolderOpen, ChevronLeft, ChevronRight,
  Folder, FileText, Loader2, Search,
} from 'lucide-react';
import { Group, Panel, Separator } from 'react-resizable-panels';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Badge } from '../../components/ui/badge';
import { type ChatMessage, type ArtifactEvent } from '../../hooks/useAgent';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';
import { FileView } from '../../components/artifact/FileView';
import { DocxPreview } from '../../components/artifact/DocxPreview';
import { PdfPreview } from '../../components/artifact/PdfPreview';
import { getFiles, readFile, fetchFileBlob, type FileInfo } from '../../lib/api';

type TabKey = 'results' | 'workspace';

const BINARY_PREVIEW_EXTENSIONS = /\.(docx|pdf)$/i;
const PREVIEWABLE_EXTENSIONS = /\.(md|mdx|txt|csv|tsv|json|yaml|yml|toml|xml|html|css|scss|sql|py|js|ts|tsx|jsx|sh|bash|go|rs|java|kt|rb|php|c|cpp|h|cs|swift|r|lua|dart|log|env|ini|cfg|conf|docx|pdf)$/i;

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

// ── 预览状态 ──

interface TextPreview { kind: 'text'; path: string; name: string; content: string }
interface BinaryPreview { kind: 'binary'; path: string; name: string; data: ArrayBuffer }
type FilePreview = TextPreview | BinaryPreview;

interface RightPaneProps {
  messages: ChatMessage[];
}

export const RightPane = memo(function RightPane({ messages }: RightPaneProps) {
  const [activeTab, setActiveTab] = useState<TabKey>('results');

  // ── 结果 Tab ──

  const artifacts = useMemo(() => {
    const all: { artifact: ArtifactEvent; turnIndex: number }[] = [];
    messages.forEach((msg, i) => {
      if (msg.role === 'assistant' && msg.artifacts) {
        msg.artifacts.forEach((a) => all.push({ artifact: a, turnIndex: i }));
      }
    });
    return all;
  }, [messages]);

  const [activeArtifact, setActiveArtifact] = useState(0);
  useEffect(() => {
    if (artifacts.length > 0) setActiveArtifact(artifacts.length - 1);
  }, [artifacts.length]);

  const safeIdx = Math.min(activeArtifact, artifacts.length - 1);
  const currentArtifact = artifacts.length > 0 ? artifacts[safeIdx] : null;

  // ── 项目空间 Tab ──

  const [currentPath, setCurrentPath] = useState('');
  const [files, setFiles] = useState<FileInfo[]>([]);
  const [filesLoading, setFilesLoading] = useState(false);
  const [filesError, setFilesError] = useState<string | null>(null);
  const [searchText, setSearchText] = useState('');
  const reqId = useRef(0);

  const [preview, setPreview] = useState<FilePreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  // 切换到非 workspace tab 时释放 ArrayBuffer
  useEffect(() => {
    if (activeTab !== 'workspace') {
      setPreview(null);
      setPreviewError(null);
    }
  }, [activeTab]);

  const lastLoadedPath = useRef<string | null>(null);

  useEffect(() => {
    if (activeTab !== 'workspace') return;
    // 切回 tab 时如果目录未变则跳过重复请求
    if (lastLoadedPath.current === currentPath && files.length > 0) return;
    const id = ++reqId.current;
    setFilesLoading(true);
    setFilesError(null);
    getFiles(currentPath)
      .then((items) => {
        if (id !== reqId.current) return;
        items.sort((a, b) => {
          if (a.is_dir !== b.is_dir) return a.is_dir ? -1 : 1;
          return a.name.localeCompare(b.name);
        });
        setFiles(items);
        lastLoadedPath.current = currentPath;
      })
      .catch((e) => {
        if (id !== reqId.current) return;
        setFilesError(e instanceof Error ? e.message : '加载失败');
      })
      .finally(() => {
        if (id === reqId.current) setFilesLoading(false);
      });
  }, [currentPath, activeTab]); // eslint-disable-line react-hooks/exhaustive-deps

  const filteredFiles = useMemo(() => {
    if (!searchText.trim()) return files;
    const q = searchText.toLowerCase();
    return files.filter((f) => f.name.toLowerCase().includes(q));
  }, [files, searchText]);

  const navigateUp = useCallback(() => {
    const parts = currentPath.split('/').filter(Boolean);
    parts.pop();
    setCurrentPath(parts.join('/'));
    setSearchText('');
  }, [currentPath]);

  const openFile = useCallback(async (file: FileInfo) => {
    setPreviewLoading(true);
    setPreviewError(null);
    setPreview(null);
    try {
      if (BINARY_PREVIEW_EXTENSIONS.test(file.name)) {
        const buf = await fetchFileBlob(file.path);
        setPreview({ kind: 'binary', path: file.path, name: file.name, data: buf });
      } else {
        const result = await readFile(file.path);
        setPreview({ kind: 'text', path: file.path, name: file.name, content: result.content });
      }
    } catch (e) {
      setPreviewError(e instanceof Error ? e.message : '读取失败');
    } finally {
      setPreviewLoading(false);
    }
  }, []);

  // ── Render ──

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden">
      {/* 顶部 Tab 栏 */}
      <div
        className="shrink-0 flex items-center gap-0 px-2"
        style={{ borderBottom: '1px solid var(--glass-border, rgba(77,108,248,0.08))' }}
      >
        {(['results', 'workspace'] as const).map((tab) => {
          const isActive = activeTab === tab;
          const label = tab === 'results' ? '结果' : '项目空间';
          const count = tab === 'results' ? artifacts.length : 0;
          return (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`relative px-4 py-3 text-sm font-medium transition-colors ${
                isActive ? 'text-indigo-500' : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              {label}
              {count > 0 && (
                <Badge variant="secondary" className="ml-1.5 text-[10px] bg-indigo-500/10 text-indigo-400">
                  {count}
                </Badge>
              )}
              {isActive && (
                <span className="absolute bottom-0 left-2 right-2 h-[2px] bg-indigo-500 rounded-t" />
              )}
            </button>
          );
        })}
      </div>

      {/* ── 结果 Tab ── */}
      {activeTab === 'results' && (
        artifacts.length === 0 ? (
          <div className="flex-1 flex items-center justify-center p-4">
            <div className="text-center text-zinc-500">
              <BarChart3 className="w-10 h-10 mx-auto mb-3 text-zinc-700" />
              <p className="text-sm">对话中产生的图表和文档将显示在这里</p>
            </div>
          </div>
        ) : (
          <div className="flex-1 flex flex-col overflow-hidden">
            {artifacts.length > 1 && (
              <div className="shrink-0 px-4 pt-3 pb-1">
                <div className="flex items-center gap-1">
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
                  <button
                    onClick={() => setActiveArtifact(Math.min(artifacts.length - 1, safeIdx + 1))}
                    disabled={safeIdx === artifacts.length - 1}
                    className="p-0.5 rounded text-zinc-500 hover:text-zinc-300 disabled:opacity-30 shrink-0"
                  >
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
                <div className="text-center text-[10px] text-zinc-600 mt-1">
                  {safeIdx + 1} / {artifacts.length}
                </div>
              </div>
            )}
            <ScrollArea className="flex-1">
              <div className="p-4">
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
              </div>
            </ScrollArea>
          </div>
        )
      )}

      {/* ── 项目空间 Tab — 左右分栏（react-resizable-panels） ── */}
      {activeTab === 'workspace' && (
        <div className="flex-1 overflow-hidden">
          <Group orientation="horizontal">
            {/* 左侧：文件列表 */}
            <Panel id="ws-files" defaultSize="30%" minSize="15%" maxSize="60%">
              <div className="h-full flex flex-col overflow-hidden">
                {/* 路径导航 */}
                <div
                  className="shrink-0 px-2 py-1.5 flex items-center gap-1 text-[10px] text-zinc-500"
                  style={{ borderBottom: '1px solid var(--glass-border, rgba(77,108,248,0.06))' }}
                >
                  <button
                    onClick={() => { setCurrentPath(''); setSearchText(''); }}
                    className="hover:text-indigo-400 transition-colors font-medium"
                  >
                    工作目录
                  </button>
                  {currentPath && currentPath.split('/').filter(Boolean).map((seg, i, arr) => (
                    <span key={i} className="flex items-center gap-0.5">
                      <span className="text-zinc-600">/</span>
                      <button
                        onClick={() => setCurrentPath(arr.slice(0, i + 1).join('/'))}
                        className="hover:text-indigo-400 transition-colors truncate max-w-[60px]"
                        title={seg}
                      >
                        {seg}
                      </button>
                    </span>
                  ))}
                </div>

                {/* 搜索框 */}
                <div className="shrink-0 px-2 py-1.5" style={{ borderBottom: '1px solid var(--glass-border, rgba(77,108,248,0.06))' }}>
                  <div className="relative">
                    <Search className="absolute left-2 top-[5px] h-3 w-3 text-zinc-400" />
                    <input
                      value={searchText}
                      onChange={(e) => setSearchText(e.target.value)}
                      placeholder="搜索..."
                      className="w-full pl-6 pr-2 py-1 bg-zinc-50 rounded text-[11px] text-zinc-700 placeholder:text-zinc-400 focus:outline-none focus:ring-1 focus:ring-indigo-400"
                      style={{ border: '1px solid rgba(77,108,248,0.1)' }}
                    />
                  </div>
                </div>

                {/* 文件列表 */}
                <ScrollArea className="flex-1">
                  <div className="py-0.5">
                    {currentPath && !filesLoading && (
                      <button
                        onClick={navigateUp}
                        className="w-full flex items-center gap-1.5 px-2 py-1 text-left text-[11px] hover:bg-indigo-500/5 transition-colors text-zinc-500"
                      >
                        <ChevronLeft className="w-3 h-3 shrink-0" />
                        <span>返回上级</span>
                      </button>
                    )}

                    {filesLoading ? (
                      <div className="flex items-center justify-center py-8 text-zinc-400 text-[11px]">
                        <Loader2 className="w-3.5 h-3.5 animate-spin mr-1" /> 加载中...
                      </div>
                    ) : filesError ? (
                      <div className="text-center py-8 text-red-400 text-[11px]">{filesError}</div>
                    ) : filteredFiles.length === 0 ? (
                      <div className="text-center py-8 text-zinc-400 text-[11px]">
                        <FolderOpen className="w-5 h-5 mx-auto mb-1.5 text-zinc-300" />
                        {files.length === 0 ? '目录为空' : '无匹配'}
                      </div>
                    ) : (
                      filteredFiles.map((f) => {
                        if (f.is_dir) {
                          return (
                            <button
                              key={f.path}
                              onClick={() => { setCurrentPath(f.path); setSearchText(''); }}
                              className="w-full flex items-center gap-1.5 px-2 py-1 text-left text-[11px] hover:bg-indigo-500/5 transition-colors"
                            >
                              <Folder className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
                              <span className="text-zinc-700 truncate flex-1">{f.name}</span>
                              <ChevronRight className="w-3 h-3 text-zinc-400 shrink-0" />
                            </button>
                          );
                        }
                        const canPreview = PREVIEWABLE_EXTENSIONS.test(f.name);
                        const isSelected = preview?.path === f.path;
                        return (
                          <button
                            key={f.path}
                            onClick={() => canPreview && openFile(f)}
                            disabled={!canPreview}
                            className={`w-full flex items-center gap-1.5 px-2 py-1 text-left text-[11px] transition-colors disabled:opacity-40 ${
                              isSelected
                                ? 'bg-indigo-500/10 text-indigo-600'
                                : 'hover:bg-indigo-500/5 text-zinc-600'
                            }`}
                          >
                            <FileText className="w-3.5 h-3.5 shrink-0" style={{ color: isSelected ? 'var(--th-accent, #4d6cf8)' : undefined }} />
                            <span className="truncate flex-1">{f.name}</span>
                          </button>
                        );
                      })
                    )}
                  </div>
                </ScrollArea>
              </div>
            </Panel>

            <Separator className="w-1.5 hover:w-2 bg-zinc-200 hover:bg-indigo-300 transition-all cursor-col-resize" />

            {/* 右侧：文件预览 */}
            <Panel id="ws-preview" minSize="30%">
              <div className="h-full flex flex-col overflow-hidden">
                {previewLoading && (
                  <div className="flex-1 flex items-center justify-center text-zinc-400 text-xs">
                    <Loader2 className="w-4 h-4 animate-spin mr-1.5" /> 正在加载...
                  </div>
                )}

                {previewError && !previewLoading && (
                  <div className="flex-1 flex items-center justify-center text-red-400 text-xs px-4 text-center">
                    {previewError}
                  </div>
                )}

                {preview && !previewLoading && (
                  preview.kind === 'binary' && /\.pdf$/i.test(preview.name) ? (
                    <PdfPreview data={preview.data} fileName={preview.name} />
                  ) : preview.kind === 'binary' ? (
                    <DocxPreview data={preview.data} fileName={preview.name} />
                  ) : (
                    <ScrollArea className="flex-1">
                      <div className="p-3">
                        <FileView fileName={preview.name} content={preview.content} />
                      </div>
                    </ScrollArea>
                  )
                )}

                {!preview && !previewLoading && !previewError && (
                  <div className="flex-1 flex items-center justify-center text-zinc-400 text-xs">
                    选择文件以查看内容
                  </div>
                )}
              </div>
            </Panel>
          </Group>
        </div>
      )}
    </div>
  );
});
