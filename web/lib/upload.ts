import { api, ApiError, post } from "./api";
import type { Kind, Media, Work } from "./types";

export type Uploaded = Media & { existing: Work | null };

/** Send a file in pieces. If the connection drops, ask the server how much it has and carry on. */
export async function upload(
  file: File,
  kind: Kind,
  onProgress: (share: number, waiting: boolean) => void,
  signal: AbortSignal,
): Promise<Uploaded> {
  const started = await post<{ id: string; chunk: number }>("uploads", { kind, size: file.size });
  const url = `uploads/${started.id}`;
  let sent = 0;
  let failures = 0;
  while (sent < file.size) {
    signal.throwIfAborted();
    try {
      const piece = file.slice(sent, sent + started.chunk);
      const reply = await api<{ received: number }>(`${url}?offset=${sent}`, { method: "PUT", body: piece });
      sent = reply.received;
      failures = 0;
      onProgress(sent / file.size, false);
    } catch (error) {
      const temporary = error instanceof ApiError && (error.status === 0 || error.status === 429 || error.status >= 500);
      if (!temporary || ++failures > 8) throw error;
      onProgress(sent / file.size, true);
      await new Promise((resolve) => setTimeout(resolve, Math.min(1000 * 2 ** failures, 30000)));
      sent = await api<{ received: number }>(url).then((r) => r.received, () => sent);
    }
  }
  signal.throwIfAborted();
  return post<Uploaded>(`${url}/finish`);
}
