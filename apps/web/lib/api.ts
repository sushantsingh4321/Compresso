import type { ApiErrorResponse } from "@compresso/shared-contracts";

/** An error returned by the Compresso API, or a failure to reach it. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly details: unknown;

  constructor(opts: {
    status: number;
    code: string;
    message: string;
    requestId?: string | null;
    details?: unknown;
  }) {
    super(opts.message);
    this.name = "ApiError";
    this.status = opts.status;
    this.code = opts.code;
    this.requestId = opts.requestId ?? null;
    this.details = opts.details;
  }
}

function isErrorResponse(value: unknown): value is ApiErrorResponse {
  if (typeof value !== "object" || value === null || !("error" in value)) return false;
  const error = (value as { error: unknown }).error;
  return (
    typeof error === "object" &&
    error !== null &&
    typeof (error as { code?: unknown }).code === "string" &&
    typeof (error as { message?: unknown }).message === "string"
  );
}

export async function toApiError(response: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    // Non-JSON body: usually the API is down and the dev proxy answered instead.
  }
  if (isErrorResponse(body)) {
    const requestId = body.error.request_id ?? response.headers.get("x-request-id");
    return new ApiError({
      status: response.status,
      code: body.error.code,
      // Server errors carry a reference so support can find the log entry.
      message:
        response.status >= 500 && requestId
          ? `${body.error.message} (reference ${requestId.slice(0, 12)})`
          : body.error.message,
      requestId,
      details: body.error.details,
    });
  }
  return new ApiError({
    status: response.status,
    code: response.status >= 500 ? "service_unavailable" : "unexpected_response",
    message:
      response.status >= 500
        ? "The Compresso API is not reachable right now."
        : `Unexpected response (${response.status}).`,
    requestId: response.headers.get("x-request-id"),
  });
}

type Json = Record<string, unknown> | unknown[];

/** Calls `/api/v1{path}` on the same origin (rewritten to FastAPI by Next.js). */
export async function api<T>(
  path: string,
  init: Omit<RequestInit, "body"> & { json?: Json } = {},
): Promise<T> {
  const { json, headers, ...rest } = init;
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      credentials: "same-origin",
      ...rest,
      headers: {
        Accept: "application/json",
        ...(json !== undefined ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: json !== undefined ? JSON.stringify(json) : undefined,
    });
  } catch {
    throw new ApiError({
      status: 0,
      code: "network_error",
      message: "Could not reach Compresso. Check your connection and try again.",
    });
  }
  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
