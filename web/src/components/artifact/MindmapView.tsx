import { useEffect, useMemo, useRef, useState, useCallback } from 'react';
import { Transformer } from 'markmap-lib';
import { Markmap } from 'markmap-view';
import { Download, Maximize2, Minimize2 } from 'lucide-react';
import { downloadBlob } from '../../lib/download';

interface MindmapViewProps {
  /** 嵌套 Markdown（标题 + 列表）。YAML frontmatter 会被自动剥离。 */
  markdown: string;
}

// Transformer 无状态，提到模块级避免重复构造
const transformer = new Transformer();

/** 剥离 Markdown 开头的 YAML frontmatter，避免 `type: mindmap` 之类元信息污染图 */
function stripFrontmatter(md: string): string {
  if (!md.startsWith('---')) return md;
  const m = md.match(/^---\s*\r?\n[\s\S]*?\r?\n---\s*(\r?\n|$)/);
  return m ? md.slice(m[0].length) : md;
}

export function MindmapView({ markdown }: MindmapViewProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const mmRef = useRef<Markmap | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const toggleFullscreen = useCallback(() => setIsFullscreen(prev => !prev), []);

  const parsed = useMemo<{ root: ReturnType<Transformer['transform']>['root'] | null; error: string | null }>(() => {
    try {
      return { root: transformer.transform(stripFrontmatter(markdown)).root, error: null };
    } catch (e) {
      return { root: null, error: e instanceof Error ? e.message : '解析失败' };
    }
  }, [markdown]);

  useEffect(() => {
    if (!svgRef.current) return;
    // maxWidth: 0 → 不按像素宽度折行；配合 index.css 里的 white-space: nowrap，
    // 保证中文节点横排显示而非"一字一列"
    mmRef.current = Markmap.create(svgRef.current, { maxWidth: 0 });
    return () => {
      mmRef.current?.destroy();
      mmRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!mmRef.current || !parsed.root) return;
    mmRef.current.setData(parsed.root);
    // 下一帧 fit，避免首次渲染容器高度为 0 时 fit 失败
    const raf = requestAnimationFrame(() => mmRef.current?.fit());
    return () => cancelAnimationFrame(raf);
  }, [parsed.root]);

  // ESC 退出全屏
  useEffect(() => {
    if (!isFullscreen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setIsFullscreen(false); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isFullscreen]);

  // 全屏切换后容器尺寸变化，重新 fit 让图谱居中铺满
  useEffect(() => {
    if (!mmRef.current) return;
    const raf = requestAnimationFrame(() => mmRef.current?.fit());
    return () => cancelAnimationFrame(raf);
  }, [isFullscreen]);

  const handleExport = () => {
    if (!svgRef.current) return;
    const svgString = new XMLSerializer().serializeToString(svgRef.current);
    downloadBlob(
      new Blob([svgString], { type: 'image/svg+xml;charset=utf-8' }),
      `mindmap-${Date.now()}.svg`,
    );
  };

  if (parsed.error) {
    return (
      <div className="p-4 rounded-lg border border-red-200 bg-red-50">
        <div className="text-sm text-red-600 mb-2">思维导图渲染失败</div>
        <pre className="text-xs text-zinc-500 overflow-auto">{markdown}</pre>
        <div className="text-xs text-red-500 mt-2">{parsed.error}</div>
      </div>
    );
  }

  const toolbar = (
    <div className="absolute top-2 right-2 z-10 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
      <button
        onClick={toggleFullscreen}
        className="p-1.5 rounded-md bg-white/90 text-zinc-500 hover:text-indigo-500 border border-zinc-200 transition-colors"
        title={isFullscreen ? '退出全屏（ESC）' : '全屏'}
      >
        {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
      </button>
      <button
        onClick={handleExport}
        className="p-1.5 rounded-md bg-white/90 text-zinc-500 hover:text-indigo-500 border border-zinc-200 transition-colors"
        title="导出 SVG"
      >
        <Download className="w-4 h-4" />
      </button>
    </div>
  );

  // 单容器切换 class — React 复用 SVG 元素，markmap 实例无需重建
  return (
    <div
      className={
        isFullscreen
          ? 'fixed inset-0 z-[9999] bg-white flex flex-col group'
          : 'relative group h-full w-full bg-white flex flex-col'
      }
      style={isFullscreen ? { isolation: 'isolate' } : undefined}
    >
      {toolbar}
      <svg
        ref={svgRef}
        className={isFullscreen ? 'flex-1 w-full' : 'flex-1 w-full min-h-[400px]'}
      />
    </div>
  );
}

/** 判断一个 .md 文件是否应按思维导图渲染。
 * 两种触发方式（任一满足即可）：
 *   1) 文件名后缀 `.mindmap.md`
 *   2) YAML frontmatter 含 `type: mindmap`
 */
export function isMindmapMarkdown(fileName: string, content: string): boolean {
  if (/\.mindmap\.md$/i.test(fileName)) return true;
  if (!content.startsWith('---')) return false;
  const m = content.match(/^---\s*\r?\n([\s\S]*?)\r?\n---/);
  return !!m && /^\s*type\s*:\s*mindmap\s*$/im.test(m[1]);
}
