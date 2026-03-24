import { useEffect, useRef, useState } from "react";
import mermaid from "mermaid";

interface MermaidViewProps {
  content: string;
}

mermaid.initialize({
  startOnLoad: false,
  theme: "default",
  securityLevel: "loose",
});

export default function MermaidView({ content }: MermaidViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function render() {
      if (!containerRef.current) return;
      try {
        setError(null);
        const id = `mermaid-${Date.now()}`;
        const { svg } = await mermaid.render(id, content);
        containerRef.current.innerHTML = svg;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to render diagram");
      }
    }
    render();
  }, [content]);

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-600">
        Mermaid render error: {error}
      </div>
    );
  }

  return <div ref={containerRef} className="flex justify-center" />;
}
