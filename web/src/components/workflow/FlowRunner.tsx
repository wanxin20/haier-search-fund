import { useState } from "react";

interface RunLog {
  nodeId: string;
  status: "running" | "success" | "error";
  message: string;
  timestamp: string;
}

export default function FlowRunner() {
  const [isRunning, setIsRunning] = useState(false);
  const [logs, setLogs] = useState<RunLog[]>([]);

  function handleRun() {
    setIsRunning(true);
    setLogs([
      {
        nodeId: "start",
        status: "running",
        message: "Workflow execution started",
        timestamp: new Date().toISOString(),
      },
    ]);
    // TODO: integrate with actual workflow execution API
    setTimeout(() => {
      setLogs((prev) => [
        ...prev,
        {
          nodeId: "start",
          status: "success",
          message: "Workflow completed",
          timestamp: new Date().toISOString(),
        },
      ]);
      setIsRunning(false);
    }, 2000);
  }

  return (
    <div className="p-6">
      <div className="mb-4 flex items-center gap-4">
        <button
          onClick={handleRun}
          disabled={isRunning}
          className="rounded-lg bg-green-600 px-4 py-2 text-sm text-white hover:bg-green-700 disabled:opacity-50"
        >
          {isRunning ? "Running..." : "Run Workflow"}
        </button>
      </div>

      <div className="space-y-2">
        {logs.map((log, i) => (
          <div
            key={i}
            className={`rounded-lg border px-4 py-2 text-sm ${
              log.status === "error"
                ? "border-red-200 bg-red-50 text-red-700"
                : log.status === "success"
                  ? "border-green-200 bg-green-50 text-green-700"
                  : "border-blue-200 bg-blue-50 text-blue-700"
            }`}
          >
            <span className="font-mono text-xs">[{log.nodeId}]</span>{" "}
            {log.message}
            <span className="ml-2 text-xs opacity-50">
              {new Date(log.timestamp).toLocaleTimeString()}
            </span>
          </div>
        ))}
        {logs.length === 0 && (
          <p className="text-sm text-gray-500">
            Click "Run Workflow" to execute the current workflow.
          </p>
        )}
      </div>
    </div>
  );
}
