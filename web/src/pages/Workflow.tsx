import { useState } from "react";
import FlowEditor from "../components/workflow/FlowEditor";
import FlowRunner from "../components/workflow/FlowRunner";

type Tab = "editor" | "runner";

export default function Workflow() {
  const [activeTab, setActiveTab] = useState<Tab>("editor");

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center border-b border-gray-200 px-6 pt-4">
        <h1 className="text-2xl font-bold text-gray-900">Workflow</h1>
        <div className="ml-8 flex space-x-1">
          <button
            onClick={() => setActiveTab("editor")}
            className={`rounded-t-lg px-4 py-2 text-sm font-medium ${
              activeTab === "editor"
                ? "border-b-2 border-primary-600 text-primary-600"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            Editor
          </button>
          <button
            onClick={() => setActiveTab("runner")}
            className={`rounded-t-lg px-4 py-2 text-sm font-medium ${
              activeTab === "runner"
                ? "border-b-2 border-primary-600 text-primary-600"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            Runner
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-hidden">
        {activeTab === "editor" ? <FlowEditor /> : <FlowRunner />}
      </div>
    </div>
  );
}
