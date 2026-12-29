import { PROBLEM_STATUS } from "../api/generated/problemCodes";
import type { JsonObject } from "../api/http/jsonDecoding";
import type { UiError } from "./uiError";

/** A problem a record keeps: its code, the server's sentence and its facts; some records keep its HTTP status too. */
export interface StoredProblem {
  readonly code: string;
  readonly detail: string;
  readonly details: JsonObject;
  readonly status?: number;
}

/**
 * A problem read from a record as the one error type, so it is worded by its code like every other error (NFR-5). It is
 * history, not a failed request: it has no request to quote.
 */
export function storedProblemError({ code, detail, details, status }: StoredProblem): UiError {
  return {
    kind: "problem",
    problem: {
      type: `urn:dmw:error:${code}`,
      title: "",
      status: status ?? PROBLEM_STATUS[code] ?? 500,
      detail,
      instance: "",
      code,
      requestId: "",
      details,
    },
  };
}
