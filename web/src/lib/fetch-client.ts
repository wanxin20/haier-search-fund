const DEFAULT_TIMEOUT_MS = 30_000;

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export async function apiFetch(
  input: RequestInfo | URL,
  init?: RequestInit & { timeoutMs?: number },
): Promise<Response> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, ...fetchInit } = init ?? {};

  const controller = new AbortController();
  const existingSignal = fetchInit.signal;

  // Combine caller abort + timeout
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  if (existingSignal) {
    existingSignal.addEventListener('abort', () => controller.abort());
  }

  try {
    const resp = await fetch(input, { ...fetchInit, signal: controller.signal });

    if (resp.status === 401) {
      // Emit auth-expired event for AuthContext to handle
      window.dispatchEvent(new CustomEvent('auth:expired'));
    }

    return resp;
  } finally {
    clearTimeout(timeoutId);
  }
}
