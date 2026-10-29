import { describe, expect, it } from "vitest";
import type { ProblemDetails } from "../api/http/problemDetails";
import { DESCRIBED_PROBLEM_CODES, describeUiError, UNDESCRIBED_PROBLEM_CODES } from "./errorDescriptions";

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
      technicalDetail: "English detail",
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

  it("says what is missing for kinds of record with their own not-found text", () => {
    const pairing = { ...problem("resource_not_found", 404), details: { resource_kind: "device_authorization" } };
    const project = { ...problem("resource_not_found", 404), details: { resource_kind: "project" } };
    expect(describeUiError({ kind: "problem", problem: pairing }).messageKey).toBe(
      "errors.problem.resource_not_found.resourceKinds.device_authorization",
    );
    expect(describeUiError({ kind: "problem", problem: project }).messageKey).toBe(
      "errors.problem.resource_not_found.message",
    );
  });

  it("shows the connector's reason when an agent is unavailable, such as a missing login (F-2)", () => {
    const notLoggedIn = { ...problem("agent_unavailable", 503), detail: "The agent is not logged in on the host's PC." };
    expect(describeUiError({ kind: "problem", problem: notLoggedIn }).technicalDetail).toBe("The agent is not logged in on the host's PC.");
  });

  it("offers a retry when the server is unreachable, not when an address is wrong", () => {
    expect(describeUiError({ kind: "serverUnreachable" }).retryable).toBe(true);
    expect(describeUiError({ kind: "invalidAddress", address: "/x" }).retryable).toBe(false);
  });

  it("passes the milestone to the text of a feature that is not available yet", () => {
    expect(describeUiError({ kind: "featureUnavailable", feature: "issueReports", schedule: "M2" }).messageValues).toEqual({
      milestone: "M2",
    });
  });
});

describe("a tool that failed (tool_failed, round-B release test)", () => {
  it("has its own wording and keeps the tool's own message, folded behind Details", () => {
    const description = describeUiError({ kind: "problem", problem: { ...problem("tool_failed", 502), detail: "fictional_tool.py: line 12: KeyError 'regest'" } });
    expect(description.titleKey).toBe("errors.problem.tool_failed.title");
    expect(description.technicalDetail).toBe("fictional_tool.py: line 12: KeyError 'regest'");
    expect(description.technicalDetailFolded).toBe(true);
  });
});

describe("the catalogue against the server's codes (ratchet, rule ratchet-baselines)", () => {
  it("lists each code once: described, or waiting in the baseline, never both", () => {
    const described = new Set<string>(DESCRIBED_PROBLEM_CODES);
    expect(UNDESCRIBED_PROBLEM_CODES.filter((code) => described.has(code))).toEqual([]);
  });
});
