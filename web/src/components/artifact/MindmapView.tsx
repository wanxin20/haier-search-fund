import { useEffect, useMemo, useRef } from 'react';
import { Transformer } from 'markmap-lib';
import { Markmap } from 'markmap-view';
import { Download } from 'lucide-react';
import { downloadBlob } from '../../lib/download';

interface MindmapViewProps {
  /** 嵌套 Markdown 列表，例如：`# 根\n## 一级\n- 二级` */
  markdown: string;
}

// Transformer 无状态，提到模块级避免重复构造
const transformer = new Transformer();

export function MindmapView({ markdown }: MindmapViewProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const mmRef = useRef<Markmap | null>(null);

  const parsed = useMemo<{ root: ReturnType<Transformer['transform']>['root'] | null; error: string | null }>(() => {
    try {
      return { root: transformer.transform(markdown).root, error: null };
    } catch (e) {
      return { root: null, error: e instanceof Error ? e.message : '解析失败' };
    }
  }, [markdown]);

  useEffect(() => {
    if (!svgRef.current) return;
    mmRef.current = Markmap.create(svgRef.current, undefined);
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
      <div className="p-4 rounded-lg border border-red-800 bg-red-900/20">
        <div className="text-sm text-red-400 mb-2">思维导图渲染失败</div>
        <pre className="text-xs text-zinc-400 overflow-auto">{markdown}</pre>
        <div className="text-xs text-red-500 mt-2">{parsed.error}</div>
      </div>
    );
  }

  return (
    <div className="relative group h-full w-full">
      <button
        onClick={handleExport}
        className="absolute top-2 right-2 z-10 p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 opacity-0 group-hover:opacity-100 transition-opacity"
        title="导出 SVG"
      >
        <Download className="w-4 h-4" />
      </button>
      <svg ref={svgRef} className="w-full h-full min-h-[400px]" />
    </div>
  );
}
