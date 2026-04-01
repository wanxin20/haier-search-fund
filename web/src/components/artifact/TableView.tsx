import { Download } from 'lucide-react';
import { downloadBlob } from '../../lib/download';

interface TableViewProps {
  headers: string[];
  rows: unknown[][];
}

function exportCsv(headers: string[], rows: unknown[][]) {
  const escape = (v: unknown) => {
    const s = String(v ?? '');
    return s.includes(',') || s.includes('"') || s.includes('\n')
      ? `"${s.replace(/"/g, '""')}"`
      : s;
  };
  const lines = [
    headers.map(escape).join(','),
    ...rows.map((row) => row.map(escape).join(',')),
  ];
  downloadBlob(new Blob(['\uFEFF' + lines.join('\n')], { type: 'text/csv;charset=utf-8' }), `table-${Date.now()}.csv`);
}

export function TableView({ headers, rows }: TableViewProps) {
  return (
    <div className="relative group">
      <button
        onClick={() => exportCsv(headers, rows)}
        className="absolute top-2 right-2 z-10 p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 opacity-0 group-hover:opacity-100 transition-opacity"
        title="导出 CSV"
      >
        <Download className="w-4 h-4" />
      </button>
      <div className="w-full bg-zinc-900/80 overflow-auto max-h-96" style={{ border: '1px solid rgba(77,108,248,0.08)', boxShadow: '0 2px 8px rgba(77,108,248,0.06)', borderRadius: '0.75rem' }}>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-zinc-800 bg-zinc-800/50">
              {headers.map((h, i) => (
                <th key={i} className="px-4 py-2 text-left text-zinc-300 font-medium whitespace-nowrap">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, ri) => (
              <tr key={ri} className="border-b border-zinc-800/50 hover:bg-zinc-800/30">
                {row.map((cell, ci) => (
                  <td key={ci} className="px-4 py-2 text-zinc-400 whitespace-nowrap">{String(cell ?? '')}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
