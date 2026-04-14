import { useMemo } from 'react';
import type { ArtifactEvent } from '../../hooks/useAgent';
import { EchartsView } from './EchartsView';
import { MermaidView } from './MermaidView';
import { MindmapView } from './MindmapView';
import { TableView } from './TableView';
import { FileView } from './FileView';
import { Badge } from '../ui/badge';
import { detectEchartsOption, IMAGE_RE } from '../../lib/echarts-utils';

interface ArtifactRendererProps {
  artifact: ArtifactEvent;
}

export function ArtifactRenderer({ artifact }: ArtifactRendererProps) {
  const { artifact_type, data } = artifact;

  // 对 file 类型的 JSON 产物，尝试检测图表数据（复用项目文件区逻辑）
  const fileEchartsOption = useMemo(() => {
    if (artifact_type !== 'file') return null;
    const name = String(data.file_name ?? '');
    if (!/\.json$/i.test(name)) return null;
    const content = data.content;
    if (typeof content !== 'string') return null;
    return detectEchartsOption(content);
  }, [artifact_type, data]);

  switch (artifact_type) {
    case 'echarts':
      if (data.option) {
        return <EchartsView option={data.option as Record<string, unknown>} height={typeof data.height === 'number' ? data.height : undefined} fill />;
      }
      break;

    case 'mermaid':
      if (typeof data.code === 'string') {
        return <MermaidView code={data.code} />;
      }
      break;

    case 'mindmap':
      if (typeof data.markdown === 'string') {
        return <MindmapView markdown={data.markdown} />;
      }
      break;

    case 'table':
      if (Array.isArray(data.headers) && Array.isArray(data.rows)) {
        return <TableView headers={data.headers as string[]} rows={data.rows as unknown[][]} />;
      }
      break;

    case 'file': {
      const fileName = String(data.file_name ?? data.file_path ?? '文件');

      // JSON 文件检测为图表 → 渲染为 ECharts
      if (fileEchartsOption) {
        return <EchartsView option={fileEchartsOption} fill />;
      }

      // 图片文件 → 通过 API 地址渲染（结果区无二进制数据，显示文件卡片）
      if (IMAGE_RE.test(fileName) && !data.content) {
        return (
          <div className="p-4 bg-zinc-900/80 glass-card text-center">
            <Badge variant="outline" className="text-indigo-400 border-indigo-500/30 mb-2">图片</Badge>
            <p className="text-sm text-zinc-400">{fileName}</p>
            <p className="text-xs text-zinc-500 mt-1">请在「本地项目文件」标签页中查看</p>
          </div>
        );
      }

      return (
        <FileView
          fileName={fileName}
          content={typeof data.content === 'string' ? data.content : undefined}
          mimeType={typeof data.mime_type === 'string' ? data.mime_type : undefined}
          truncated={data.truncated === true}
        />
      );
    }
  }

  // Fallback: raw JSON
  return (
    <div className="p-4 bg-zinc-900/80 glass-card">
      <Badge variant="outline" className="text-indigo-400 border-indigo-500/30 mb-2">
        {artifact_type}
      </Badge>
      <pre className="text-xs text-zinc-400 overflow-auto max-h-60">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}
