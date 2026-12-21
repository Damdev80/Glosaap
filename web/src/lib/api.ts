import type { ApiError } from "@/lib/types";

export class ApiRequestError extends Error {
  readonly status: number;
  readonly code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
  }
}

interface FetchOptions {
  signal?: AbortSignal;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function extractApiError(body: unknown, status: number): ApiError {
  const fallback: ApiError = { code: `HTTP_${status}`, message: `Error HTTP ${status}` };
  if (!isRecord(body)) return fallback;
  const detail = body.detail;
  if (isRecord(detail)) {
    return {
      code: typeof detail.code === "string" ? detail.code : fallback.code,
      message: typeof detail.message === "string" ? detail.message : fallback.message,
    };
  }
  if (typeof detail === "string" && detail) {
    return { code: fallback.code, message: detail };
  }
  if (typeof body.error === "string" && body.error) {
    return { code: fallback.code, message: body.error };
  }
  return fallback;
}

async function buildRequestError(resp: Response): Promise<ApiRequestError> {
  let body: unknown = null;
  try {
    body = await resp.json();
  } catch (e) {
    // An abort while reading the body must stay an abort, never a request error
    if (isAbortError(e)) throw e;
    body = null;
  }
  const { code, message } = extractApiError(body, resp.status);
  return new ApiRequestError(resp.status, code, message);
}

export async function fetchJson<T>(url: string, opts: FetchOptions = {}): Promise<T> {
  const resp = await fetch(url, { cache: "no-store", signal: opts.signal });
  if (!resp.ok) {
    throw await buildRequestError(resp);
  }
  return (await resp.json()) as T;
}

function parseFilename(header: string | null): string | null {
  if (!header) return null;
  const star = /filename\*\s*=\s*(?:UTF-8'')?([^;]+)/i.exec(header);
  if (star) {
    try {
      return decodeURIComponent(star[1].trim().replace(/^"|"$/g, ""));
    } catch {
      // fall through to the plain filename
    }
  }
  const plain = /filename\s*=\s*"?([^";]+)"?/i.exec(header);
  return plain ? plain[1].trim() : null;
}

export async function fetchBlob(
  url: string,
  opts: FetchOptions & { defaultFilename: string }
): Promise<{ blob: Blob; filename: string }> {
  const resp = await fetch(url, { cache: "no-store", signal: opts.signal });
  if (!resp.ok) {
    throw await buildRequestError(resp);
  }
  const blob = await resp.blob();
  const filename =
    parseFilename(resp.headers.get("Content-Disposition")) || opts.defaultFilename;
  return { blob, filename };
}

export function isAbortError(e: unknown): boolean {
  return (
    (typeof DOMException !== "undefined" &&
      e instanceof DOMException &&
      e.name === "AbortError") ||
    (e instanceof Error && e.name === "AbortError")
  );
}
