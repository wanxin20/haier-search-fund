import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "../stores/auth";
import { listFiles, type FileNode } from "../services/server";

export function useFileTree(projectId: string | undefined) {
  const token = useAuthStore((s) => s.token);

  return useQuery<FileNode[]>({
    queryKey: ["files", projectId],
    queryFn: () => listFiles(projectId!, { token: token ?? undefined }),
    enabled: !!projectId && !!token,
  });
}

/**
 * Flatten a file tree into a list of paths for context picking.
 */
export function flattenFileTree(nodes: FileNode[], prefix = ""): string[] {
  const paths: string[] = [];
  for (const node of nodes) {
    const fullPath = prefix ? `${prefix}/${node.name}` : node.name;
    paths.push(fullPath);
    if (node.children) {
      paths.push(...flattenFileTree(node.children, fullPath));
    }
  }
  return paths;
}
