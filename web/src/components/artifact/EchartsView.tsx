import { useEffect, useRef, useMemo, useState, useCallback } from 'react';
import * as echarts from 'echarts';
import { Download, Maximize2, Minimize2 } from 'lucide-react';
import { downloadDataUrl } from '../../lib/download';

interface EchartsViewProps {
  option: Record<string, unknown>;
  /** 固定高度（px），与 fill 互斥 */
  height?: number;
  /** 填满父容器（父容器需有明确高度） */
  fill?: boolean;
}

function sanitizeGraphOption(opt: Record<string, unknown>): Record<string, unknown> {
  const series = opt.series;
  if (!Array.isArray(series)) return opt;

  const cleaned = series.map((s: Record<string, unknown>) => {
    if (s?.type !== 'graph' || !Array.isArray(s.data)) return s;

    const seen = new Set<string>();
    const data = (s.data as Record<string, unknown>[]).filter((node) => {
      const name = String(node.name ?? '');
      if (seen.has(name)) return false;
      seen.add(name);
      return true;
    });

    const links = Array.isArray(s.links)
      ? (s.links as Record<string, unknown>[]).filter(
          (link) => seen.has(String(link.source)) && seen.has(String(link.target)),
        )
      : s.links;

    return { ...s, data, links };
  });

  return { ...opt, series: cleaned };
}

export function EchartsView({ option, height = 360, fill = false }: EchartsViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const safeOption = useMemo(() => sanitizeGraphOption(option), [option]);

  const toggleFullscreen = useCallback(() => setIsFullscreen(prev => !prev), []);

  // Init chart + update option (deferred to allow container layout)
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const initAndSet = () => {
      try {
        if (!chartRef.current || chartRef.current.isDisposed()) {
          chartRef.current = echarts.init(el, 'dark');
        }
        chartRef.current.setOption(safeOption as echarts.EChartsOption, { notMerge: true });
      } catch (e) {
        console.warn('[EchartsView] setOption failed:', e);
      }
    };

    if (el.clientWidth > 0) {
      initAndSet();
    } else {
      const timer = setTimeout(initAndSet, 50);
      return () => clearTimeout(timer);
    }
  }, [safeOption]);

  // Observe container resize
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    let debounceTimer: ReturnType<typeof setTimeout>;
    const ro = new ResizeObserver(() => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        if (chartRef.current && !chartRef.current.isDisposed()) {
          chartRef.current.resize();
        }
      }, 150);
    });
    ro.observe(el);
    return () => {
      ro.disconnect();
      clearTimeout(debounceTimer);
    };
  }, []);

  // Dispose on unmount
  useEffect(() => {
    return () => {
      if (chartRef.current && !chartRef.current.isDisposed()) {
        chartRef.current.dispose();
      }
    };
  }, []);

  const handleExport = () => {
    if (!chartRef.current) return;
    const url = chartRef.current.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#18181b' });
    downloadDataUrl(url, `chart-${Date.now()}.png`);
  };

  // ESC 退出全屏
  useEffect(() => {
    if (!isFullscreen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setIsFullscreen(false); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isFullscreen]);

  // 全屏切换后触发 resize
  useEffect(() => {
    if (chartRef.current && !chartRef.current.isDisposed()) {
      // 延迟一帧等 DOM 尺寸更新
      requestAnimationFrame(() => chartRef.current?.resize());
    }
  }, [isFullscreen]);

  const toolbar = (
    <div className="absolute top-2 right-2 z-10 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
      <button
        onClick={toggleFullscreen}
        className="p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 transition-colors"
        title={isFullscreen ? '退出全屏' : '全屏'}
      >
        {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
      </button>
      <button
        onClick={handleExport}
        className="p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 transition-colors"
        title="导出 PNG"
      >
        <Download className="w-4 h-4" />
      </button>
    </div>
  );

  if (isFullscreen) {
    return (
      <div
        className="fixed inset-0 z-[9999] bg-zinc-900 flex flex-col group"
        style={{ isolation: 'isolate' }}
      >
        {toolbar}
        <div ref={containerRef} className="flex-1 w-full" />
      </div>
    );
  }

  return (
    <div className={`relative group ${fill ? 'h-full' : ''}`}>
      {toolbar}
      <div
        ref={containerRef}
        className="w-full bg-zinc-900/80 glass-card"
        style={fill ? { height: '100%' } : { height }}
      />
    </div>
  );
}
