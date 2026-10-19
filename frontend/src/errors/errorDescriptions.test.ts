import { describe, expect, it } from "vitest";
import type { ProblemDetails } from "../api/http/problemDetails";
import { describeUiError } from "./errorDescriptions";

function problem(code: string, status: number, requestId = ""): ProblemDetails {
  return { type: `urn:dmw:error:${code}`, title: "", status, detail: "English detail", instance: "/", code, requestId, details: {} };
}

describe("describeUiError", () => {
  it("keys a known problem's text on its code, not on the server's English detail", () => {
    const description = describeUiError({ kind: "problem", problem: problem("dependency_unavailable", 503, "fictional-request") });
    expect(description).toMatchObject({
      titleKey: "errors.problem.dependency_unavailable.title",
      messageKey: "errors.problem.dependency_unavailable.message",
      tone: "error",
      retryable: true,
      requestId: "fictional-request",
    });
  });

  it("names an unknown code instead of passing it off as a known one", () => {
    const description = describeUiError({ kind: "problem", problem: problem("item_not_found", 404) });
    expect(description).toMatchObject({
      titleKey: "errors.problem.unknown.title",
      messageValues: { code: "item_not_found", status: 404 },
      tone: "warning",
      retryable: false,
      requestId: null,
    });
  });

  it("offers a retry when the server is unreachable, not when an address is wrong", () => {
    expect(describeUiError({ kind: "serverUnreachable" }).retryable).toBe(true);
    expect(describeUiError({ kind: "invalidAddress", address: "/x" }).retryable).toBe(false);
  });

  it("passes the milestone to the text of a feature that is not available yet", () => {
    expect(describeUiError({ kind: "featureUnavailable", feature: "reviews", schedule: "M5" }).messageValues).toEqual({
      milestone: "M5",
    });
  });
});
