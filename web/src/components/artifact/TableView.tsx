interface TableViewProps {
  headers: string[];
  rows: unknown[][];
}

export function TableView({ headers, rows }: TableViewProps) {
  return (
    <div className="w-full rounded-lg border border-zinc-800 bg-zinc-900/80 overflow-auto max-h-96">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-zinc-800 bg-zinc-800/50">
            {headers.map((h, i) => (
              <th key={i} className="px-4 py-2 text-left text-zinc-300 font-medium whitespace-nowrap">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, ri) => (
            <tr key={ri} className="border-b border-zinc-800/50 hover:bg-zinc-800/30">
              {row.map((cell, ci) => (
                <td key={ci} className="px-4 py-2 text-zinc-400 whitespace-nowrap">
                  {String(cell ?? '')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
