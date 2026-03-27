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

let _refreshing: Promise<boolean> | null = null;

async function tryRefreshToken(): Promise<boolean> {
  // Deduplicate concurrent refresh attempts
  if (_refreshing) return _refreshing;
  _refreshing = (async () => {
    try {
      const token = window.__AGENT_TOKEN__ ?? '';
      const res = await fetch('/agent/auth/token/refresh', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
      });
      if (!res.ok) return false;
      const data = await res.json();
      if (data.token) {
        window.__AGENT_TOKEN__ = data.token;
        return true;
      }
      return false;
    } catch {
      return false;
    } finally {
      _refreshing = null;
    }
  })();
  return _refreshing;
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
    // Attempt token refresh before forcing logout
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      // Retry with updated token and a fresh timeout
      const retryHeaders = new Headers(fetchInit.headers);
      retryHeaders.set('Authorization', `Bearer ${window.__AGENT_TOKEN__ ?? ''}`);
      const retrySignals: AbortSignal[] = [AbortSignal.timeout(timeoutMs)];
      if (fetchInit.signal) retrySignals.push(fetchInit.signal);
      return fetch(input, { ...fetchInit, headers: retryHeaders, signal: AbortSignal.any(retrySignals) });
    }
    window.dispatchEvent(new CustomEvent('auth:expired'));
  }

  return resp;
}
