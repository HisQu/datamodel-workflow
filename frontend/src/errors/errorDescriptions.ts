import type { UiError } from "./uiError";

/**
 * Problem codes of the DMW server (`server/src/dmw/kernel/errors.py`, `ErrorCode`) that the
 * web app has its own wording for. Each has `errors.problem.<code>.title` and `.message`
 * in every locale; the locale test checks that. Other codes get a generic text that names
 * the code, so a new server code is never mistaken for a known one.
 */
export const DESCRIBED_PROBLEM_CODES = [
  "internal_error",
  "configuration_invalid",
  "dependency_unavailable",
  "invalid_identifier",
  "invalid_version_reference",
  "illegal_state_transition",
  "request_validation_failed",
  "malformed_request",
  "route_not_found",
  "method_not_allowed",
] as const;

type DescribedProblemCode = (typeof DESCRIBED_PROBLEM_CODES)[number];

/** Codes where trying again can help: the cause is temporary or on the server's side. */
const RETRYABLE_PROBLEM_CODES: ReadonlySet<string> = new Set<DescribedProblemCode>([
  "internal_error",
  "dependency_unavailable",
]);

export interface UiErrorDescription {
  readonly titleKey: string;
  readonly messageKey: string;
  readonly messageValues: Readonly<Record<string, string | number>>;
  readonly tone: "error" | "warning";
  /** Offer "Try again" when the caller can retry. */
  readonly retryable: boolean;
  /** Quote this when reporting the problem; it is in every server log line. */
  readonly requestId: string | null;
}

/** What the user is told about an error, as i18n keys. `featureUnavailable` is shown by
 * `ComingInMilestone` instead, but is described too so every kind has a text. */
export function describeUiError(error: UiError): UiErrorDescription {
  switch (error.kind) {
    case "problem": {
      const { code, requestId, status } = error.problem;
      const described = isDescribedProblemCode(code);
      return {
        titleKey: described ? `errors.problem.${code}.title` : "errors.problem.unknown.title",
        messageKey: described ? `errors.problem.${code}.message` : "errors.problem.unknown.message",
        messageValues: { code, status },
        tone: status >= 500 ? "error" : "warning",
        retryable: RETRYABLE_PROBLEM_CODES.has(code),
        requestId: requestId === "" ? null : requestId,
      };
    }
    case "serverUnreachable":
      return simpleDescription("serverUnreachable", "error", true);
    case "unexpectedResponse":
      return {
        ...simpleDescription("unexpectedResponse", "error", true),
        messageValues: { status: error.status },
      };
    case "featureUnavailable":
      return {
        ...simpleDescription("featureUnavailable", "warning", false),
        messageValues: { milestone: error.milestone },
      };
    case "invalidAddress":
      return {
        ...simpleDescription("invalidAddress", "warning", false),
        messageValues: { address: error.address },
      };
    case "unexpected":
      return simpleDescription("unexpected", "error", true);
  }
}

function simpleDescription(
  kind: Exclude<UiError["kind"], "problem">,
  tone: UiErrorDescription["tone"],
  retryable: boolean,
): UiErrorDescription {
  return {
    titleKey: `errors.${kind}.title`,
    messageKey: `errors.${kind}.message`,
    messageValues: {},
    tone,
    retryable,
    requestId: null,
  };
}

function isDescribedProblemCode(code: string): code is DescribedProblemCode {
  return (DESCRIBED_PROBLEM_CODES as readonly string[]).includes(code);
}
