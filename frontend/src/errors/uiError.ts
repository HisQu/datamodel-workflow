import type { ProblemDetails } from "../api/http/problemDetails";

/**
 * The one error type of the web app (NFR-5). Every failure the user can see is one of these
 * kinds, and `ErrorNotice` is the one component that displays it.
 */
export type UiError =
  /** The server answered with RFC 9457 problem details. */
  | { readonly kind: "problem"; readonly problem: ProblemDetails }
  /** No answer: the server is down, or the network or a proxy failed. */
  | { readonly kind: "serverUnreachable" }
  /** No answer in time: a proxy (504) or the app stopped waiting; the server may still be working. */
  | { readonly kind: "serverTimedOut" }
  /** A proxy refused the request's body as too large (413) before the server saw it, so no problem details say by how much. */
  | { readonly kind: "requestTooLarge" }
  /** The server answered, but not in the form the API contract promises. */
  | {
      readonly kind: "unexpectedResponse";
      readonly status: number;
      readonly reason: UnexpectedResponseReason;
    }
  /** An answer this tab could not read, while a newer build of the app is served (F89). */
  | { readonly kind: "appOutdated" }
  /** A link in the address bar that does not name anything the app can open. */
  | { readonly kind: "invalidAddress"; readonly address: string }
  /** The session owner started no sign-in: one runs, or the tab holds a session (`signInRefusalIn`, #339). */
  | ({ readonly kind: "signInRefused" } & SignInRefusal)
  /** A programming error or an exception nobody expected. Always logged. */
  | { readonly kind: "unexpected"; readonly cause: unknown };

export type UnexpectedResponseReason = "notProblemDetails" | "invalidJson" | "contractViolation";

/** Why no sign-in started; it names only the tab's own account. */
export type SignInRefusal =
  { readonly reason: "signInRunning" } | { readonly reason: "alreadySignedIn"; readonly email: string };

/** Carries a `UiError` through `throw` and promise rejection. */
export class UiErrorException extends Error {
  readonly uiError: UiError;

  constructor(uiError: UiError) {
    super(`UI error: ${uiError.kind}`);
    this.name = "UiErrorException";
    this.uiError = uiError;
  }
}

/** Turn anything caught into a `UiError`. Unknown exceptions keep their cause. */
export function toUiError(caught: unknown): UiError {
  if (caught instanceof UiErrorException) {
    return caught.uiError;
  }
  return { kind: "unexpected", cause: caught };
}

/** Whether the server answered with problem details of this code. */
/** The server's lock after too many failed attempts (sign-in's backoff, `rate_limited`): how many whole
 * minutes it holds, or `null` for any other failure. */
export function lockMinutesOf(error: UiError): number | null {
  if (error.kind !== "problem" || error.problem.code !== "rate_limited") return null;
  const seconds = error.problem.details["retry_after_seconds"];
  return typeof seconds === "number" && seconds > 0 ? Math.ceil(seconds / 60) : 1;
}

export function isProblemWithCode(error: UiError, code: string): boolean {
  return error.kind === "problem" && error.problem.code === code;
}

/**
 * Whether the error is a fault of DMW's own, which a person cannot act on but can report (PRV-182): an
 * exception in the web app, an answer it cannot read, or a server error (5xx, by the status the server's
 * registry gives the code). Anything else, a refusal or a value to correct included, says what to do instead.
 * `reportUiError` logs exactly these, and `describeUiError` offers exactly these for a report.
 */
export function isFaultOfDmw(error: UiError): boolean {
  return (
    error.kind === "unexpected" ||
    error.kind === "unexpectedResponse" ||
    (error.kind === "problem" && error.problem.status >= 500)
  );
}

/**
 * Whether the answer was about the thing asked for: the person is signed out, may not see it or it is gone; a proxy
 * says the first two without problem details. Any other failure (no answer, the server's own fault, a limit on how
 * often to ask) says nothing of the thing.
 */
export function isAnswerAboutTheThing(error: UiError): boolean {
  if (error.kind === "unexpectedResponse") return error.status === UNAUTHORIZED || error.status === FORBIDDEN;
  return error.kind === "problem" && error.problem.status < 500 && error.problem.status !== TOO_MANY_REQUESTS;
}
const UNAUTHORIZED = 401;
const FORBIDDEN = 403;
const TOO_MANY_REQUESTS = 429;

/**
 * Log what the user cannot act on, so nothing is swallowed: the faults of DMW (`isFaultOfDmw`).
 * Expected states, such as a rejected request, are only shown in the UI.
 */
export function reportUiError(error: UiError): void {
  if (!isFaultOfDmw(error)) return;
  if (error.kind === "unexpected") console.error("Unexpected error in the web app.", error.cause);
  else if (error.kind === "unexpectedResponse")
    console.error(`Unexpected server response (HTTP ${error.status}): ${error.reason}.`);
  else if (error.kind === "problem")
    console.error(`Server error ${error.problem.code} (request ${error.problem.requestId}): ${error.problem.detail}`);
}
