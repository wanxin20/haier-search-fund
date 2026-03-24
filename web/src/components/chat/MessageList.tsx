import { useRef, useEffect } from "react";
import type { Message } from "../../stores/chat";
import type { ParsedArtifact } from "../../lib/artifact-parser";
import MessageBubble from "./MessageBubble";

interface MessageListProps {
  messages: Message[];
  streamingText?: string;
  isStreaming: boolean;
  onArtifactClick?: (artifact: ParsedArtifact) => void;
}

export default function MessageList({
  messages,
  streamingText,
  isStreaming,
  onArtifactClick,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingText]);

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6">
      <div className="mx-auto max-w-3xl space-y-4">
        {messages.map((msg) => (
          <MessageBubble
            key={msg.id}
            message={msg}
            onArtifactClick={onArtifactClick}
          />
        ))}

        {isStreaming && streamingText && (
          <div className="rounded-lg bg-white p-4 shadow-sm">
            <p className="whitespace-pre-wrap text-gray-800">{streamingText}</p>
            <span className="mt-1 inline-block h-4 w-1 animate-pulse bg-primary-500" />
          </div>
        )}

        <div ref={bottomRef} />
      </div>
    </div>
  );
}
