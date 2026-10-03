export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly errorId?: string;

  constructor(message: string, status: number, code?: string, errorId?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.errorId = errorId;
  }
}

function record(value: unknown): Record<string, unknown> | undefined {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : undefined;
}

export function apiError(response: Response, payload: unknown): ApiError {
  const envelope = record(payload);
  const detail = record(envelope?.detail) ?? envelope;
  const message =
    typeof envelope?.detail === "string"
      ? envelope.detail
      : typeof detail?.message === "string"
        ? detail.message
        : `Request failed (${response.status})`;
  return new ApiError(
    message,
    response.status,
    typeof detail?.code === "string" ? detail.code : undefined,
    typeof detail?.error_id === "string" ? detail.error_id : undefined,
  );
}

/** Unwrap an inferred generated response without introducing an untyped fetch API. */
export function requireData<T>(result: {
  data?: T;
  error?: unknown;
  response: Response;
}): T {
  if (!result.response.ok) throw apiError(result.response, result.error);
  if (result.data === undefined) {
    throw new ApiError("The server returned no response data", result.response.status);
  }
  return result.data;
}
