import { useProjectStore } from "../stores/project";
import ChatWindow from "../components/chat/ChatWindow";
import ArtifactPanel from "../components/artifact/ArtifactPanel";
import { useState } from "react";
import type { ParsedArtifact } from "../lib/artifact-parser";

export default function Chat() {
  const currentProject = useProjectStore((s) => s.currentProject);
  const [activeArtifact, setActiveArtifact] = useState<ParsedArtifact | null>(null);

  if (!currentProject) {
    return (
      <div className="flex h-full items-center justify-center">
        <p className="text-gray-500">Select or create a project to start chatting.</p>
      </div>
    );
  }

  return (
    <div className="flex h-full">
      <div className={`flex-1 ${activeArtifact ? "w-1/2" : "w-full"}`}>
        <ChatWindow
          projectId={currentProject.id}
          onArtifactClick={setActiveArtifact}
        />
      </div>
      {activeArtifact && (
        <div className="w-1/2 border-l border-gray-200">
          <ArtifactPanel
            artifact={activeArtifact}
            onClose={() => setActiveArtifact(null)}
          />
        </div>
      )}
    </div>
  );
}
