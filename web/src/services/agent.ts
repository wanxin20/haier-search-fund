/**
 * HTTP client for the local agent API (runs on the user's machine or container).
 */

const AGENT_BASE = "/agent";

interface AgentChatRequest {
  message: string;
  projectId: string;
  conversationId?: string;
  context?: {
    files?: string[];
    skills?: string[];
    knowledgeBases?: string[];
  };
}

interface AgentHealthResponse {
  status: "ok" | "error";
  version: string;
  uptime: number;
}

function agentHeaders(token?: string): HeadersInit {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

/**
 * Send a chat message to the agent and receive an SSE stream.
 * Returns the raw Response for SSE consumption.
 */
export async function sendAgentChat(
  request: AgentChatRequest,
  token?: string,
  signal?: AbortSignal
): Promise<Response> {
  const response = await fetch(`${AGENT_BASE}/v1/chat`, {
    method: "POST",
    headers: {
      ...agentHeaders(token),
      Accept: "text/event-stream",
    },
    body: JSON.stringify(request),
    signal,
  });

  if (!response.ok) {
    const errorBody = await response.text();
    throw new Error(`Agent chat failed (${response.status}): ${errorBody}`);
  }

  return response;
}

/**
 * Stop the current agent task.
 */
export async function stopAgentTask(
  conversationId: string,
  token?: string
): Promise<void> {
  const response = await fetch(`${AGENT_BASE}/v1/stop`, {
    method: "POST",
    headers: agentHeaders(token),
    body: JSON.stringify({ conversationId }),
  });

  if (!response.ok) {
    throw new Error(`Failed to stop agent task: ${response.status}`);
  }
}

/**
 * Check agent health.
 */
export async function checkAgentHealth(token?: string): Promise<AgentHealthResponse> {
  const response = await fetch(`${AGENT_BASE}/v1/health`, {
    headers: agentHeaders(token),
  });

  if (!response.ok) {
    throw new Error(`Agent health check failed: ${response.status}`);
  }

  return response.json();
}

/**
 * List available tools/skills from the agent.
 */
export async function listAgentTools(
  token?: string
): Promise<Array<{ name: string; description: string; parameters: Record<string, unknown> }>> {
  const response = await fetch(`${AGENT_BASE}/v1/tools`, {
    headers: agentHeaders(token),
  });

  if (!response.ok) {
    throw new Error(`Failed to list agent tools: ${response.status}`);
  }

  return response.json();
}
