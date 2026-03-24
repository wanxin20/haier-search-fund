import { useState } from "react";
import type { FileNode } from "../../services/server";

interface FileTreeProps {
  nodes: FileNode[];
  onSelect?: (path: string) => void;
  selectedPath?: string;
}

interface FileTreeNodeProps {
  node: FileNode;
  depth: number;
  onSelect?: (path: string) => void;
  selectedPath?: string;
}

function FileTreeNode({ node, depth, onSelect, selectedPath }: FileTreeNodeProps) {
  const [expanded, setExpanded] = useState(depth < 2);
  const isDir = node.type === "directory";
  const isSelected = node.path === selectedPath;

  return (
    <div>
      <button
        onClick={() => {
          if (isDir) {
            setExpanded(!expanded);
          } else {
            onSelect?.(node.path);
          }
        }}
        className={`flex w-full items-center gap-1 rounded px-2 py-1 text-left text-sm hover:bg-gray-100 ${
          isSelected ? "bg-primary-50 text-primary-700" : "text-gray-700"
        }`}
        style={{ paddingLeft: `${depth * 16 + 8}px` }}
      >
        <span className="text-xs">
          {isDir ? (expanded ? "v" : ">") : " "}
        </span>
        <span className="truncate">{node.name}</span>
        {!isDir && node.size !== undefined && (
          <span className="ml-auto text-xs text-gray-400">
            {formatSize(node.size)}
          </span>
        )}
      </button>

      {isDir && expanded && node.children && (
        <div>
          {node.children.map((child) => (
            <FileTreeNode
              key={child.path}
              node={child}
              depth={depth + 1}
              onSelect={onSelect}
              selectedPath={selectedPath}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function FileTree({ nodes, onSelect, selectedPath }: FileTreeProps) {
  return (
    <div className="overflow-y-auto text-sm">
      {nodes.map((node) => (
        <FileTreeNode
          key={node.path}
          node={node}
          depth={0}
          onSelect={onSelect}
          selectedPath={selectedPath}
        />
      ))}
    </div>
  );
}
