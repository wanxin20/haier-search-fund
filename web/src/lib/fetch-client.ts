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

  const timeoutSignal = AbortSignal.timeout(timeoutMs);
  const signals: AbortSignal[] = [timeoutSignal];
  if (fetchInit.signal) {
    signals.push(fetchInit.signal);
  }
  const combinedSignal = AbortSignal.any(signals);

  const resp = await fetch(input, { ...fetchInit, signal: combinedSignal });

  if (resp.status === 401) {
    window.dispatchEvent(new CustomEvent('auth:expired'));
  }

  return resp;
}
