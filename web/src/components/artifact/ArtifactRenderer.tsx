import type { ArtifactEvent } from '../../hooks/useAgent';
import { EchartsView } from './EchartsView';
import { MermaidView } from './MermaidView';
import { TableView } from './TableView';
import { Badge } from '../ui/badge';
import { FileText } from 'lucide-react';

interface ArtifactRendererProps {
  artifact: ArtifactEvent;
}

export function ArtifactRenderer({ artifact }: ArtifactRendererProps) {
  const { artifact_type, data } = artifact;

  switch (artifact_type) {
    case 'echarts':
      if (data.option) {
        return <EchartsView option={data.option as Record<string, unknown>} />;
      }
      break;

    case 'mermaid':
      if (typeof data.code === 'string') {
        return <MermaidView code={data.code} />;
      }
      break;

    case 'table':
      if (Array.isArray(data.headers) && Array.isArray(data.rows)) {
        return <TableView headers={data.headers as string[]} rows={data.rows as unknown[][]} />;
      }
      break;

    case 'file':
      return (
        <div className="flex items-center gap-3 p-3 rounded-lg border border-zinc-800 bg-zinc-900/80">
          <FileText className="w-5 h-5 text-indigo-400" />
          <div>
            <div className="text-sm text-zinc-200">{String(data.file_name ?? data.file_path ?? '文件')}</div>
            {typeof data.mime_type === 'string' && (
              <div className="text-xs text-zinc-400">{data.mime_type}</div>
            )}
          </div>
        </div>
      );
  }

  // Fallback: raw JSON
  return (
    <div className="p-4 rounded-lg border border-zinc-800 bg-zinc-900/80">
      <Badge variant="outline" className="text-indigo-400 border-indigo-500/30 mb-2">
        {artifact_type}
      </Badge>
      <pre className="text-xs text-zinc-400 overflow-auto max-h-60">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}
