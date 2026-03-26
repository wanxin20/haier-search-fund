import { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import { Download } from 'lucide-react';

interface EchartsViewProps {
  option: Record<string, unknown>;
}

export function EchartsView({ option }: EchartsViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts>();

  useEffect(() => {
    if (!containerRef.current) return;
    if (!chartRef.current) {
      chartRef.current = echarts.init(containerRef.current, 'dark');
    }
    chartRef.current.setOption(option as echarts.EChartsOption, { notMerge: true });
    const handleResize = () => chartRef.current?.resize();
    window.addEventListener('resize', handleResize);
    return () => { window.removeEventListener('resize', handleResize); };
  }, [option]);

  useEffect(() => {
    return () => { chartRef.current?.dispose(); };
  }, []);

  const handleExport = () => {
    if (!chartRef.current) return;
    const url = chartRef.current.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#18181b' });
    const a = document.createElement('a');
    a.href = url;
    a.download = `chart-${Date.now()}.png`;
    a.click();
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
        className="w-full rounded-lg border border-zinc-800 bg-zinc-900/80"
        style={{ height: 360 }}
      />
    </div>
  );
}
