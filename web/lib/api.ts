export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly fields: Record<string, string> = {},
    readonly data: Record<string, unknown> = {},
  ) {
    super(message);
  }
}

function csrf() {
  return document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? "";
}

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const { method = "GET", body } = init;
  const raw = body instanceof FormData || body instanceof Blob;
  const headers: Record<string, string> = method === "GET" ? {} : { "X-CSRFToken": csrf() };
  if (body instanceof Blob) headers["Content-Type"] = "application/octet-stream";
  else if (body !== undefined && !raw) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(`/api/v1/${path}`, {
      method,
      headers,
      body: raw ? (body as BodyInit) : body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("You seem to be offline. Check your connection and try again.", 0);
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const fallback = response.status === 429 ? "Too many tries. Wait a minute." : "Something went wrong. Try again.";
    throw new ApiError(data?.error ?? fallback, response.status, data?.fields, data ?? {});
  }
  return data as T;
}

export const post = <T,>(path: string, body: unknown = {}) => api<T>(path, { method: "POST", body });
