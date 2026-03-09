export class ApiError extends Error {
  status: number;
  body: string;
  contentType: string;

  constructor(message: string, status: number, body: string, contentType: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
    this.contentType = contentType;
  }
}

function truncate(input: string, maxLength: number): string {
  if (input.length <= maxLength) {
    return input;
  }
  return `${input.slice(0, maxLength)}...`;
}

function extractMessageFromJson(payload: unknown): string | undefined {
  if (!payload || typeof payload !== "object") {
    return undefined;
  }

  const record = payload as Record<string, unknown>;
  const fields = ["message", "detail", "error"];
  for (const field of fields) {
    const value = record[field];
    if (typeof value === "string" && value.trim()) {
      return value;
    }
  }
  return undefined;
}

export async function parseJsonResponse<T>(response: Response): Promise<T> {
  const contentType = response.headers.get("content-type") || "";
  const bodyText = await response.text();
  const bodySnippet = truncate(bodyText.replace(/\s+/g, " ").trim(), 220);

  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    if (contentType.includes("application/json")) {
      try {
        const parsed = JSON.parse(bodyText);
        const extracted = extractMessageFromJson(parsed);
        if (extracted) {
          message = `HTTP ${response.status}: ${extracted}`;
        }
      } catch {
        // Keep default message.
      }
    } else if (bodySnippet) {
      message = `HTTP ${response.status}: ${bodySnippet}`;
    }
    throw new ApiError(message, response.status, bodyText, contentType);
  }

  if (!bodyText.trim()) {
    return {} as T;
  }

  try {
    return JSON.parse(bodyText) as T;
  } catch {
    throw new ApiError(
      "Expected JSON response but received non-JSON content.",
      response.status,
      bodyText,
      contentType
    );
  }
}
