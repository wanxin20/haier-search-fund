import type { ArtifactEvent } from '../../hooks/useAgent';
import { EchartsView } from './EchartsView';
import { MermaidView } from './MermaidView';
import { TableView } from './TableView';
import { FileView } from './FileView';
import { Badge } from '../ui/badge';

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
        <FileView
          fileName={String(data.file_name ?? data.file_path ?? '文件')}
          content={typeof data.content === 'string' ? data.content : undefined}
          mimeType={typeof data.mime_type === 'string' ? data.mime_type : undefined}
          truncated={data.truncated === true}
        />
      );
  }

  // Fallback: raw JSON
  return (
    <div className="p-4 bg-zinc-900/80" style={{ border: '1px solid rgba(77,108,248,0.08)', boxShadow: '0 2px 8px rgba(77,108,248,0.06)', borderRadius: '0.75rem' }}>
      <Badge variant="outline" className="text-indigo-400 border-indigo-500/30 mb-2">
        {artifact_type}
      </Badge>
      <pre className="text-xs text-zinc-400 overflow-auto max-h-60">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}
