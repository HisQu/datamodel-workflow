import { describe, expect, it } from "vitest";
import type { ProblemPayload } from "../../../api/threads/liveMessages";
import { routeNotReadyOf } from "./routeReadiness";

function problem(code: string, details: ProblemPayload["problem"]["details"]): ProblemPayload["problem"] {
  return { title: "x", status: 422, detail: "The host's connector cannot run this route now.", code, details };
}

// Spec: CW-1. A Thread whose agent isn't signed in or installed on the host's PC says which agent, on which PC, and the fix there.
describe("an agent that isn't ready on the host's PC", () => {
  it("is named when module C says it isn't signed in or installed there", () => {
    expect(routeNotReadyOf(problem("capability_mismatch", { missing: ["not_logged_in"], agent_id: "claude-code" }))).toEqual({ reason: "not_logged_in", agentId: "claude-code" });
    expect(routeNotReadyOf(problem("capability_mismatch", { missing: ["not_installed"], agent_id: "codex" }))).toEqual({ reason: "not_installed", agentId: "codex" });
  });

  it("is not claimed for any other reason, another code, or a problem that names no agent", () => {
    expect(routeNotReadyOf(problem("capability_mismatch", { missing: ["route"] }))).toBeNull();
    expect(routeNotReadyOf(problem("capability_mismatch", { missing: ["failed"], agent_id: "codex" }))).toBeNull();
    expect(routeNotReadyOf(problem("capability_mismatch", { missing: ["not_logged_in"] }))).toBeNull();
    expect(routeNotReadyOf(problem("agent_unavailable", { missing: ["not_logged_in"], agent_id: "codex" }))).toBeNull();
  });
});
