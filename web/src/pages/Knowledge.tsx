import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "../stores/auth";
import { listKnowledgeBases } from "../services/server";

export default function Knowledge() {
  const token = useAuthStore((s) => s.token);
  const { data: bases, isLoading } = useQuery({
    queryKey: ["knowledgeBases"],
    queryFn: () => listKnowledgeBases({ token: token ?? undefined }),
    enabled: !!token,
  });

  return (
    <div className="p-6">
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Knowledge Bases</h1>
        <button className="rounded-lg bg-primary-600 px-4 py-2 text-sm text-white hover:bg-primary-700">
          New Knowledge Base
        </button>
      </div>

      {isLoading ? (
        <p className="text-gray-500">Loading...</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {(bases ?? []).map((kb) => (
            <div
              key={kb.id}
              className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm"
            >
              <h3 className="font-semibold text-gray-900">{kb.name}</h3>
              <p className="mt-1 text-sm text-gray-500">
                {kb.document_count} documents
              </p>
              <p className="mt-1 text-xs text-gray-400">
                Created {new Date(kb.created_at).toLocaleDateString()}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
