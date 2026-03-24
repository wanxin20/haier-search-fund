import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Message } from "../../stores/chat";
import type { ParsedArtifact } from "../../lib/artifact-parser";

interface MessageBubbleProps {
  message: Message;
  onArtifactClick?: (artifact: ParsedArtifact) => void;
}

export default function MessageBubble({ message, onArtifactClick }: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[80%] rounded-lg px-4 py-3 ${
          isUser
            ? "bg-primary-600 text-white"
            : "bg-white text-gray-800 shadow-sm"
        }`}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <div className="prose prose-sm max-w-none">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {/* Tool calls */}
        {message.toolCalls && message.toolCalls.length > 0 && (
          <div className="mt-2 space-y-1">
            {message.toolCalls.map((tc, i) => (
              <div
                key={i}
                className="rounded bg-gray-100 px-2 py-1 text-xs text-gray-600"
              >
                <span className="font-mono font-medium">{tc.name}</span>
                <span className="ml-2">({tc.status})</span>
              </div>
            ))}
          </div>
        )}

        {/* Artifacts */}
        {message.artifacts && message.artifacts.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {message.artifacts.map((artifact, i) => (
              <button
                key={i}
                onClick={() => onArtifactClick?.(artifact)}
                className="rounded-md border border-gray-200 bg-gray-50 px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-100"
              >
                {artifact.title} ({artifact.type})
              </button>
            ))}
          </div>
        )}

        <p className="mt-1 text-right text-xs opacity-50">
          {new Date(message.timestamp).toLocaleTimeString()}
        </p>
      </div>
    </div>
  );
}
