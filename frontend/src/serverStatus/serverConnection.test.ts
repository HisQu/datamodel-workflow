import { describe, expect, it } from "vitest";
import type { UiError } from "../errors/uiError";
import { connectionAfterFailedReadinessCheck } from "./serverConnection";

function problemError(code: string, status: number): UiError {
  return {
    kind: "problem",
    problem: {
      type: `urn:dmw:error:${code}`,
      title: "",
      status,
      detail: "",
      instance: "/health/ready",
      code,
      requestId: "",
      details: {},
    },
  };
}

describe("connectionAfterFailedReadinessCheck", () => {
  // Spec (live, 30 Nov; Sol round 4): no answer in time (the shared client's serverTimedOut) reads as
  // just that: neither as an unreachable server nor as one known to run.
  it("reads a check that got no answer in time as that, not as an unreachable server", () => {
    expect(connectionAfterFailedReadinessCheck({ kind: "serverTimedOut" })).toEqual({ status: "timedOut" });
    // reads no answer as an unreachable server.
    expect(connectionAfterFailedReadinessCheck({ kind: "serverUnreachable" })).toEqual({ status: "unreachable" });
  });

  it("reads dependency_unavailable as a server without its database", () => {
    expect(connectionAfterFailedReadinessCheck(problemError("dependency_unavailable", 503))).toEqual({
      status: "databaseUnavailable",
    });
  });

  it("reads any other answer, such as a proxy's 404, as a faulty connection", () => {
    const error = problemError("route_not_found", 404);
    expect(connectionAfterFailedReadinessCheck(error)).toEqual({ status: "faulty", error });
  });
});
