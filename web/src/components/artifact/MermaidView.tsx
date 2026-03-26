import { useEffect, useRef, useState } from 'react';
import mermaid from 'mermaid';
import { Download } from 'lucide-react';

mermaid.initialize({ startOnLoad: false, theme: 'dark', securityLevel: 'strict' });

interface MermaidViewProps {
  code: string;
}

export function MermaidView({ code }: MermaidViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current || !code) return;
    const id = `mermaid-${Date.now()}`;
    setError(null);
    mermaid.render(id, code)
      .then(({ svg }) => { if (containerRef.current) containerRef.current.innerHTML = svg; })
      .catch((err) => { setError(String(err)); });
  }, [code]);

  const handleExport = () => {
    if (!containerRef.current) return;
    const svg = containerRef.current.innerHTML;
    if (!svg) return;
    const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `diagram-${Date.now()}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (error) {
    return (
      <div className="p-4 rounded-lg border border-red-800 bg-red-900/20">
        <div className="text-sm text-red-400 mb-2">Mermaid 渲染失败</div>
        <pre className="text-xs text-zinc-400 overflow-auto">{code}</pre>
      </div>
    );
  }

  return (
    <div className="relative group">
      <button
        onClick={handleExport}
        className="absolute top-2 right-2 z-10 p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 opacity-0 group-hover:opacity-100 transition-opacity"
        title="导出 SVG"
      >
        <Download className="w-4 h-4" />
      </button>
      <div
        ref={containerRef}
        className="w-full p-4 rounded-lg border border-zinc-800 bg-zinc-900/80 overflow-auto [&_svg]:max-w-full"
      />
    </div>
  );
}
