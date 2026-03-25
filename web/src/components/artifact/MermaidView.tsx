import { useEffect, useRef, useState } from 'react';
import mermaid from 'mermaid';

mermaid.initialize({
  startOnLoad: false,
  theme: 'dark',
  securityLevel: 'strict',
});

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

    mermaid
      .render(id, code)
      .then(({ svg }) => {
        if (containerRef.current) {
          containerRef.current.innerHTML = svg;
        }
      })
      .catch((err) => {
        setError(String(err));
      });
  }, [code]);

  if (error) {
    return (
      <div className="p-4 rounded-lg border border-red-800 bg-red-900/20">
        <div className="text-sm text-red-400 mb-2">Mermaid 渲染失败</div>
        <pre className="text-xs text-zinc-400 overflow-auto">{code}</pre>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="w-full p-4 rounded-lg border border-zinc-800 bg-zinc-900/80 overflow-auto [&_svg]:max-w-full"
    />
  );
}
