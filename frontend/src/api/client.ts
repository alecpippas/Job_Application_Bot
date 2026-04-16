import type { ApiEnvelope, ApiErrorBody, ValidationDetails } from "./types";

export class ApiError extends Error {
  readonly code: string;
  readonly httpStatus: number;
  readonly details?: unknown;

  constructor(code: string, message: string, httpStatus: number, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.httpStatus = httpStatus;
    this.details = details;
  }
}

function apiBase(): string {
  return import.meta.env.VITE_API_BASE?.replace(/\/$/, "") ?? "";
}

function envelopePath(path: string): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${apiBase()}${p}`;
}

function logRequest(meta: { request_id: string }, path: string, method: string) {
  console.debug(`[api] ${meta.request_id} ${method} ${path}`);
}

async function readJson(res: Response): Promise<unknown> {
  const text = await res.text();
  if (!text) return null;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    throw new ApiError(
      "SYSTEM_INTERNAL_ERROR",
      "Response was not valid JSON",
      res.status,
      { raw: text.slice(0, 500) },
    );
  }
}

function isEnvelope(x: unknown): x is ApiEnvelope<unknown> {
  return (
    typeof x === "object" &&
    x !== null &&
    "meta" in x &&
    typeof (x as ApiEnvelope<unknown>).meta === "object" &&
    (x as ApiEnvelope<unknown>).meta !== null &&
    "request_id" in (x as ApiEnvelope<unknown>).meta!
  );
}

export function formatValidationDetails(details: unknown): string {
  if (!details || typeof details !== "object") return "";
  const d = details as ValidationDetails;
  if (!d.field_errors?.length) return "";
  return d.field_errors.map((e) => `${e.field_path}: ${e.message}`).join("\n");
}

export async function apiFetchJson<T>(
  path: string,
  init?: RequestInit & { parseAs?: "json" },
): Promise<T> {
  const url = envelopePath(path);
  const method = init?.method ?? "GET";
  const res = await fetch(url, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.headers as Record<string, string>),
    },
  });
  const body = await readJson(res);
  if (!isEnvelope(body)) {
    throw new ApiError("SYSTEM_INTERNAL_ERROR", "Missing API envelope", res.status, body);
  }
  logRequest(body.meta, path, method);
  if (body.error) {
    const err = body.error as ApiErrorBody;
    throw new ApiError(err.code, err.message, res.status, err.details);
  }
  if (body.data === null || body.data === undefined) {
    throw new ApiError("SYSTEM_INTERNAL_ERROR", "Success envelope missing data", res.status);
  }
  return body.data as T;
}

export async function apiUpload(
  path: string,
  form: FormData,
  init?: Omit<RequestInit, "body" | "method">,
): Promise<unknown> {
  const url = envelopePath(path);
  const res = await fetch(url, { method: "POST", body: form, ...init });
  const body = await readJson(res);
  if (!isEnvelope(body)) {
    throw new ApiError("SYSTEM_INTERNAL_ERROR", "Missing API envelope", res.status, body);
  }
  logRequest(body.meta, path, "POST");
  if (body.error) {
    const err = body.error as ApiErrorBody;
    throw new ApiError(err.code, err.message, res.status, err.details);
  }
  return body.data;
}
