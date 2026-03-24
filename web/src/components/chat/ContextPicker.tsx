import { useState } from "react";

interface ContextPickerProps {
  files: string[];
  skills: Array<{ id: string; name: string }>;
  knowledgeBases: Array<{ id: string; name: string }>;
  selectedFiles: string[];
  selectedSkills: string[];
  selectedKBs: string[];
  onFilesChange: (files: string[]) => void;
  onSkillsChange: (skills: string[]) => void;
  onKBsChange: (kbs: string[]) => void;
}

export default function ContextPicker({
  files,
  skills,
  knowledgeBases,
  selectedFiles,
  selectedSkills,
  selectedKBs,
  onFilesChange,
  onSkillsChange,
  onKBsChange,
}: ContextPickerProps) {
  const [isOpen, setIsOpen] = useState(false);

  function toggleItem<T>(arr: T[], item: T): T[] {
    return arr.includes(item) ? arr.filter((x) => x !== item) : [...arr, item];
  }

  const totalSelected =
    selectedFiles.length + selectedSkills.length + selectedKBs.length;

  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="rounded-md border border-gray-300 px-3 py-1.5 text-xs text-gray-600 hover:bg-gray-50"
      >
        Context {totalSelected > 0 && `(${totalSelected})`}
      </button>

      {isOpen && (
        <div className="absolute bottom-full left-0 mb-2 w-72 rounded-lg border border-gray-200 bg-white p-3 shadow-lg">
          {/* Files */}
          <div className="mb-3">
            <h4 className="mb-1 text-xs font-semibold text-gray-500">Files</h4>
            <div className="max-h-32 space-y-1 overflow-y-auto">
              {files.map((f) => (
                <label key={f} className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={selectedFiles.includes(f)}
                    onChange={() => onFilesChange(toggleItem(selectedFiles, f))}
                  />
                  <span className="truncate">{f}</span>
                </label>
              ))}
            </div>
          </div>

          {/* Skills */}
          <div className="mb-3">
            <h4 className="mb-1 text-xs font-semibold text-gray-500">Skills</h4>
            <div className="space-y-1">
              {skills.map((s) => (
                <label key={s.id} className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={selectedSkills.includes(s.id)}
                    onChange={() =>
                      onSkillsChange(toggleItem(selectedSkills, s.id))
                    }
                  />
                  {s.name}
                </label>
              ))}
            </div>
          </div>

          {/* Knowledge Bases */}
          <div>
            <h4 className="mb-1 text-xs font-semibold text-gray-500">
              Knowledge Bases
            </h4>
            <div className="space-y-1">
              {knowledgeBases.map((kb) => (
                <label key={kb.id} className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={selectedKBs.includes(kb.id)}
                    onChange={() =>
                      onKBsChange(toggleItem(selectedKBs, kb.id))
                    }
                  />
                  {kb.name}
                </label>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
