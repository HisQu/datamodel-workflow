import { UiErrorException } from "../errors/uiError";
import { apiUrl } from "./apiConfiguration";
import { JsonContractError } from "./jsonDecoding";
import { PROBLEM_JSON_MEDIA_TYPE } from "./problemDetails";
import { uiErrorFromFailedResponse } from "./problemResponses";

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface JsonRequest<TResponse> {
  readonly method: HttpMethod;
  /** A path of the DMW API, such as `/health/ready`. */
  readonly path: `/${string}`;
  /** Sent as JSON when present. */
  readonly body?: unknown;
  readonly signal?: AbortSignal;
  /** Checks the response against the API contract and returns it typed. */
  readonly decodeResponse: (body: unknown) => TResponse;
}

const ACCEPTED_MEDIA_TYPES = `application/json, ${PROBLEM_JSON_MEDIA_TYPE}`;

/**
 * Send one request to the DMW API and return its decoded JSON body.
 *
 * Rejects with `UiErrorException` for every failure: no answer (`serverUnreachable`), a
 * problem details answer (`problem`), or an answer that breaks the contract
 * (`unexpectedResponse`). An aborted request rejects with the browser's `AbortError`.
 */
export async function requestJson<TResponse>(request: JsonRequest<TResponse>): Promise<TResponse> {
  const headers = new Headers({ Accept: ACCEPTED_MEDIA_TYPES });
  if (request.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(apiUrl(request.path), {
      method: request.method,
      headers,
      body: request.body === undefined ? null : JSON.stringify(request.body),
      credentials: "same-origin",
      signal: request.signal ?? null,
    });
  } catch (error) {
    if (isAbortError(error)) {
      throw error;
    }
    // `fetch` rejects only when no HTTP answer arrived at all.
    throw new UiErrorException({ kind: "serverUnreachable" });
  }

  if (!response.ok) {
    throw new UiErrorException(await uiErrorFromFailedResponse(response));
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch (error) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new UiErrorException({
      kind: "unexpectedResponse",
      status: response.status,
      reason: "invalidJson",
    });
  }

  try {
    return request.decodeResponse(body);
  } catch (error) {
    if (error instanceof JsonContractError) {
      console.error(`Response of ${request.method} ${request.path} breaks the API contract.`, error);
      throw new UiErrorException({
        kind: "unexpectedResponse",
        status: response.status,
        reason: "contractViolation",
      });
    }
    throw error;
  }
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}
