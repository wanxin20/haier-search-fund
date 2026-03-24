import { useCallback } from "react";
import { useAgent } from "../../hooks/useAgent";
import { useChatStore, type Message } from "../../stores/chat";
import { parseArtifacts, type ParsedArtifact } from "../../lib/artifact-parser";
import MessageList from "./MessageList";
import InputBar from "./InputBar";

interface ChatWindowProps {
  projectId: string;
  onArtifactClick?: (artifact: ParsedArtifact) => void;
}

export default function ChatWindow({ projectId, onArtifactClick }: ChatWindowProps) {
  const { messages, addMessage, isStreaming } = useChatStore();

  const agent = useAgent({
    projectId,
    onDone: (fullText) => {
      const { text, artifacts } = parseArtifacts(fullText);
      const msg: Message = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: text,
        timestamp: new Date().toISOString(),
        artifacts,
      };
      addMessage(msg);
    },
  });

  const handleSend = useCallback(
    (text: string) => {
      const userMsg: Message = {
        id: crypto.randomUUID(),
        role: "user",
        content: text,
        timestamp: new Date().toISOString(),
      };
      addMessage(userMsg);
      agent.send(text);
    },
    [addMessage, agent]
  );

  return (
    <div className="flex h-full flex-col">
      <MessageList
        messages={messages}
        streamingText={agent.text}
        isStreaming={agent.isActive}
        onArtifactClick={onArtifactClick}
      />
      <InputBar
        onSend={handleSend}
        onStop={agent.stop}
        isStreaming={agent.isActive}
        disabled={!projectId}
      />
    </div>
  );
}
