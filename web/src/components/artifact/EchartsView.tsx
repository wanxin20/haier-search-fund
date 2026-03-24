import { useMemo } from "react";
import ReactEChartsCore from "echarts-for-react";
import { parseEchartsOption } from "../../lib/artifact-parser";

interface EchartsViewProps {
  content: string;
}

export default function EchartsView({ content }: EchartsViewProps) {
  const option = useMemo(() => parseEchartsOption(content), [content]);

  if (!option) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-600">
        Failed to parse ECharts option. Please check the JSON format.
      </div>
    );
  }

  return (
    <ReactEChartsCore
      option={option}
      style={{ height: "400px", width: "100%" }}
      notMerge
      lazyUpdate
    />
  );
}
