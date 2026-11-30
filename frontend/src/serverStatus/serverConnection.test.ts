import { describe, expect, it } from "vitest";
import type { UiError } from "../errors/uiError";
import { connectionAfterFailedReadinessCheck } from "./serverConnection";

function problemError(code: string, status: number): UiError {
  return {
    kind: "problem",
    problem: { type: `urn:dmw:error:${code}`, title: "", status, detail: "", instance: "/health/ready", code, requestId: "", details: {} },
  };
}

describe("connectionAfterFailedReadinessCheck", () => {
  it("reads no answer as an unreachable server", () => {
    expect(connectionAfterFailedReadinessCheck({ kind: "serverUnreachable" })).toEqual({ status: "unreachable" });
  });

  // Spec (live, 30 Nov): a proxy's 504 means the server runs but did not answer in time; the
  // indicator must not tell the person to check whether it runs (the shared client's serverTimedOut).
  it("reads an answer that came too late as a slow server, not an unreachable one", () => {
    expect(connectionAfterFailedReadinessCheck({ kind: "serverTimedOut" })).toEqual({ status: "timedOut" });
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
