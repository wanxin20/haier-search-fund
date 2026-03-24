export default function Memory() {
  return (
    <div className="p-6">
      <h1 className="mb-6 text-2xl font-bold text-gray-900">Memory</h1>
      <p className="text-gray-500">
        View and manage the agent's long-term memory, including extracted
        entities, relationships, and conversation summaries.
      </p>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        {/* Entities section */}
        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <h2 className="mb-3 text-lg font-semibold text-gray-800">
            Entities
          </h2>
          <p className="text-sm text-gray-500">
            No entities stored yet. Start a conversation to build memory.
          </p>
        </div>

        {/* Summaries section */}
        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <h2 className="mb-3 text-lg font-semibold text-gray-800">
            Conversation Summaries
          </h2>
          <p className="text-sm text-gray-500">
            No summaries available.
          </p>
        </div>
      </div>
    </div>
  );
}
