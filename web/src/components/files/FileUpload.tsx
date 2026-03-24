import { useCallback, useRef, useState } from "react";
import { useAuthStore } from "../../stores/auth";
import { uploadFile } from "../../services/server";

interface FileUploadProps {
  projectId: string;
  targetPath?: string;
  onUploadComplete?: () => void;
}

export default function FileUpload({
  projectId,
  targetPath = "/",
  onUploadComplete,
}: FileUploadProps) {
  const token = useAuthStore((s) => s.token);
  const inputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFiles = useCallback(
    async (files: FileList | null) => {
      if (!files || files.length === 0) return;
      setUploading(true);
      setError(null);

      try {
        for (const file of Array.from(files)) {
          await uploadFile(projectId, file, targetPath, {
            token: token ?? undefined,
          });
        }
        onUploadComplete?.();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Upload failed");
      } finally {
        setUploading(false);
        if (inputRef.current) {
          inputRef.current.value = "";
        }
      }
    },
    [projectId, targetPath, token, onUploadComplete]
  );

  return (
    <div>
      <input
        ref={inputRef}
        type="file"
        multiple
        onChange={(e) => handleFiles(e.target.files)}
        className="hidden"
      />
      <button
        onClick={() => inputRef.current?.click()}
        disabled={uploading}
        className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-50"
      >
        {uploading ? "Uploading..." : "Upload Files"}
      </button>
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}
