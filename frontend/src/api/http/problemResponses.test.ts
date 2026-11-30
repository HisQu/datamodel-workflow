import { describe, expect, it } from "vitest";
import { uiErrorFromFailedResponseBody } from "./problemResponses";

// The shape `server/src/dmw/api/problem_responses.py` sends; fictional request ID.
const READINESS_PROBLEM = {
  type: "urn:dmw:error:dependency_unavailable",
  title: "Dependency unavailable",
  status: 503,
  detail: "MongoDB is not reachable.",
  instance: "/health/ready",
  code: "dependency_unavailable",
  request_id: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a",
  details: { dependency: "mongodb" },
};

describe("uiErrorFromFailedResponseBody", () => {
  it("reads DMW problem details into a typed problem error", () => {
    expect(
      uiErrorFromFailedResponseBody(503, "application/problem+json", JSON.stringify(READINESS_PROBLEM)),
    ).toEqual({
      kind: "problem",
      problem: {
        type: READINESS_PROBLEM.type,
        title: READINESS_PROBLEM.title,
        status: 503,
        detail: READINESS_PROBLEM.detail,
        instance: READINESS_PROBLEM.instance,
        code: "dependency_unavailable",
        requestId: READINESS_PROBLEM.request_id,
        details: { dependency: "mongodb" },
      },
    });
  });

  it("accepts problem details sent as plain JSON with a charset", () => {
    const error = uiErrorFromFailedResponseBody(
      503,
      "application/json; charset=utf-8",
      JSON.stringify(READINESS_PROBLEM),
    );
    expect(error.kind).toBe("problem");
  });

  it("fills members that are missing or have the wrong type, but keeps code and status", () => {
    const error = uiErrorFromFailedResponseBody(
      404,
      "application/problem+json",
      JSON.stringify({ status: 404, code: "route_not_found", title: 7, details: [] }),
    );
    expect(error).toEqual({
      kind: "problem",
      problem: {
        type: "about:blank",
        title: "",
        status: 404,
        detail: "",
        instance: "",
        code: "route_not_found",
        requestId: "",
        details: {},
      },
    });
  });

  it.each([
    ["no code", { status: 500, detail: "Internal Server Error" }],
    ["an empty code", { status: 500, code: "" }],
    ["no status", { code: "internal_error" }],
    ["a status that is not an integer", { status: "500", code: "internal_error" }],
    ["an array body", [READINESS_PROBLEM]],
  ])("reports JSON with %s as an unexpected response", (_case, body) => {
    expect(uiErrorFromFailedResponseBody(500, "application/problem+json", JSON.stringify(body))).toEqual({
      kind: "unexpectedResponse",
      status: 500,
      reason: "notProblemDetails",
    });
  });

  it.each([502, 503])("reads a gateway's own %i page as an unreachable server", (status) => {
    expect(uiErrorFromFailedResponseBody(status, "text/html", "<html>Bad Gateway</html>")).toEqual({
      kind: "serverUnreachable",
    });
    expect(uiErrorFromFailedResponseBody(status, "text/plain", "")).toEqual({ kind: "serverUnreachable" });
  });

  // Spec (live, 30 Nov): a proxy's 504 means the server took longer than the proxy waits, so it
  // runs and may still be working; the page must not tell the person to check it is running.
  it("reads a gateway's own 504 page as a server that took too long", () => {
    expect(uiErrorFromFailedResponseBody(504, "text/html", "<html>504 Gateway Time-out</html>")).toEqual({ kind: "serverTimedOut" });
  });

  it("keeps a 503 with problem details as the server's own answer", () => {
    expect(
      uiErrorFromFailedResponseBody(503, "application/problem+json", JSON.stringify(READINESS_PROBLEM)).kind,
    ).toBe("problem");
  });

  it("reports any other body that is not problem details as an unexpected response", () => {
    expect(uiErrorFromFailedResponseBody(500, "text/html", "<html>Error</html>")).toEqual({
      kind: "unexpectedResponse",
      status: 500,
      reason: "notProblemDetails",
    });
  });

  it("reports a JSON content type with a broken body as invalid JSON", () => {
    expect(uiErrorFromFailedResponseBody(500, "application/problem+json", "{ not json")).toEqual({
      kind: "unexpectedResponse",
      status: 500,
      reason: "invalidJson",
    });
  });
});
