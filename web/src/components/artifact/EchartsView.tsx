import { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import { Download } from 'lucide-react';
import { downloadDataUrl } from '../../lib/download';

interface EchartsViewProps {
  option: Record<string, unknown>;
}

export function EchartsView({ option }: EchartsViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);

  // Init chart + update option
  useEffect(() => {
    if (!containerRef.current) return;
    if (!chartRef.current) {
      chartRef.current = echarts.init(containerRef.current, 'dark');
    }
    chartRef.current.setOption(option as echarts.EChartsOption, { notMerge: true });
  }, [option]);

  // Observe container resize (panel collapse/expand) — separate from option effect
  // to avoid recreating the observer on every option change.
  useEffect(() => {
    if (!containerRef.current) return;
    let debounceTimer: ReturnType<typeof setTimeout>;
    const ro = new ResizeObserver(() => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => chartRef.current?.resize(), 150);
    });
    ro.observe(containerRef.current);
    return () => {
      ro.disconnect();
      clearTimeout(debounceTimer);
    };
  }, []);

  // Dispose on unmount
  useEffect(() => {
    return () => { chartRef.current?.dispose(); };
  }, []);

  const handleExport = () => {
    if (!chartRef.current) return;
    const url = chartRef.current.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#18181b' });
    downloadDataUrl(url, `chart-${Date.now()}.png`);
  };

  return (
    <div className="relative group">
      <button
        onClick={handleExport}
        className="absolute top-2 right-2 z-10 p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 opacity-0 group-hover:opacity-100 transition-opacity"
        title="导出 PNG"
      >
        <Download className="w-4 h-4" />
      </button>
      <div
        ref={containerRef}
        className="w-full bg-zinc-900/80"
        style={{ height: 360, border: '1px solid rgba(77,108,248,0.08)', boxShadow: '0 2px 8px rgba(77,108,248,0.06)', borderRadius: '0.75rem' }}
      />
    </div>
  );
}
