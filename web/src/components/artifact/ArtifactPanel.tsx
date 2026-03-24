import type { ParsedArtifact } from "../../lib/artifact-parser";
import MarkdownView from "./MarkdownView";
import EchartsView from "./EchartsView";
import MermaidView from "./MermaidView";
import PDFViewer from "./PDFViewer";

interface ArtifactPanelProps {
  artifact: ParsedArtifact;
  onClose: () => void;
}

export default function ArtifactPanel({ artifact, onClose }: ArtifactPanelProps) {
  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-gray-200 px-4 py-3">
        <div>
          <h3 className="text-sm font-semibold text-gray-900">
            {artifact.title}
          </h3>
          <span className="text-xs text-gray-500">{artifact.type}</span>
        </div>
        <button
          onClick={onClose}
          className="rounded p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
        >
          Close
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto p-4">
        {artifact.type === "markdown" && (
          <MarkdownView content={artifact.content} />
        )}
        {artifact.type === "echarts" && (
          <EchartsView content={artifact.content} />
        )}
        {artifact.type === "mermaid" && (
          <MermaidView content={artifact.content} />
        )}
        {artifact.type === "pdf" && <PDFViewer url={artifact.content} />}
        {artifact.type === "code" && (
          <pre className="overflow-x-auto rounded-lg bg-gray-900 p-4 text-sm text-green-400">
            <code>{artifact.content}</code>
          </pre>
        )}
        {artifact.type === "table" && (
          <MarkdownView content={artifact.content} />
        )}
      </div>
    </div>
  );
}
