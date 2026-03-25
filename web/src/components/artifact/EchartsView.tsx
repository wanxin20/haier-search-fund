import { useEffect, useRef } from 'react';
import * as echarts from 'echarts';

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

    return () => {
      window.removeEventListener('resize', handleResize);
    };
  }, [option]);

  // Dispose on unmount
  useEffect(() => {
    return () => {
      chartRef.current?.dispose();
    };
  }, []);

  return (
    <div
      ref={containerRef}
      className="w-full rounded-lg border border-zinc-800 bg-zinc-900/80"
      style={{ height: 360 }}
    />
  );
}
