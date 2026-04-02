/**
 * useSSEStream — SSE 流解析工具函数
 *
 * 从 Response.body 读取 SSE 帧，解析 `data: {...}` 行为 JSON 对象，
 * 逐个回调 onEvent。共享给 useAgent + Workflow 两套 SSE 消费者。
 */

/** 从 ReadableStream 逐帧读取 SSE 事件，回调 onEvent */
export async function readSSEStream<T = Record<string, unknown>>(
  body: ReadableStream<Uint8Array>,
  onEvent: (event: T) => void,
  signal?: AbortSignal,
): Promise<void> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  try {
    while (true) {
      if (signal?.aborted) break;
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split('\n\n');
      buffer = frames.pop() ?? '';

      for (const frame of frames) {
        if (!frame.startsWith('data: ')) continue;
        try {
          const event = JSON.parse(frame.slice(6)) as T;
          onEvent(event);
        } catch {
          // skip malformed frames
        }
      }
    }
  } finally {
    if (signal?.aborted) await reader.cancel();
    reader.releaseLock();
  }
}
