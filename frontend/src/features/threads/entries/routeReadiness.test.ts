import { describe, expect, it } from "vitest";
import type { ProblemPayload } from "../../../api/threads/liveMessages";
import { routeNotReadyOf } from "./routeReadiness";

function problem(code: string, details: ProblemPayload["problem"]["details"]): ProblemPayload["problem"] {
  return { title: "x", status: 422, detail: "The host's connector cannot run this route now.", code, details };
}

// Spec: CW-1. A Thread whose agent isn't signed in or installed on the host's PC says which agent, on which PC, and the fix there.
describe("an agent that isn't ready on the host's PC", () => {
  it("is named with the PC it happened on when module C says it isn't signed in or installed there (Sol r2 R2-2)", () => {
    expect(
      routeNotReadyOf(
        problem("capability_mismatch", { missing: ["not_logged_in"], agent_id: "claude-code", connector_id: "pc-a" }),
      ),
    ).toEqual({ reason: "not_logged_in", agentId: "claude-code", connectorId: "pc-a" });
    expect(
      routeNotReadyOf(
        problem("capability_mismatch", { missing: ["not_installed"], agent_id: "codex", connector_id: "pc-a" }),
      ),
    ).toEqual({ reason: "not_installed", agentId: "codex", connectorId: "pc-a" });
    // is not claimed for any other reason, another code, or a problem that names no agent.
    expect(routeNotReadyOf(problem("capability_mismatch", { missing: ["route"] }))).toBeNull();
    expect(routeNotReadyOf(problem("capability_mismatch", { missing: ["failed"], agent_id: "codex" }))).toBeNull();
    expect(routeNotReadyOf(problem("capability_mismatch", { missing: ["not_logged_in"] }))).toBeNull();
    // A record from before it named its PC: the server's own sentence stays.
    expect(
      routeNotReadyOf(problem("capability_mismatch", { missing: ["not_logged_in"], agent_id: "codex" })),
    ).toBeNull();
    expect(routeNotReadyOf(problem("agent_unavailable", { missing: ["not_logged_in"], agent_id: "codex" }))).toBeNull();
  });
});

// Spec: F122, F133 (Johannes, 25 Nov 14:16): a turn that found its agent not signed in, not installed or without its
// chosen permission mode says which agent, on the turn's PC, so the fix there is offered as before a turn.
describe("an agent a turn found not ready on its PC", () => {
  const found = (details: ProblemPayload["problem"]["details"]) => ({
    ...problem("agent_unavailable", details),
    status: 503,
  });

  it("is named with the turn's PC and the connector's reason", () => {
    expect(
      routeNotReadyOf(found({ reason: "not_logged_in", agent_id: "claude-code", agent_error_code: -32000 }), "pc-a"),
    ).toEqual({ reason: "not_logged_in", agentId: "claude-code", connectorId: "pc-a" });
    expect(routeNotReadyOf(found({ reason: "not_installed", agent_id: "codex" }), "pc-a")).toEqual({
      reason: "not_installed",
      agentId: "codex",
      connectorId: "pc-a",
    });
    // A refusal naming the Run's mode is the Run's to fix (TA-3); one naming none comes from 0.1.14 or 0.1.15, which ran
    // its owner's own mode (Sol round 1, F7).
    expect(
      routeNotReadyOf(
        found({ reason: "permission_mode_unavailable", agent_id: "codex", permission_mode: "standard" }),
        "pc-a",
      ),
    ).toEqual({ reason: "permission_mode_unavailable", agentId: "codex", connectorId: "pc-a", runsChoice: true });
    expect(routeNotReadyOf(found({ reason: "permission_mode_unavailable", agent_id: "codex" }), "pc-a")).toEqual({
      reason: "permission_mode_unavailable",
      agentId: "codex",
      connectorId: "pc-a",
      runsChoice: false,
    });
    // keeps the general words for a record that names no agent or PC, and for any other reason.
    // A connector from before it named the agent.
    expect(routeNotReadyOf(found({ reason: "not_logged_in", agent_error_code: -32000 }), "pc-a")).toBeNull();
    expect(routeNotReadyOf(found({ reason: "not_logged_in", agent_id: "codex" }))).toBeNull();
    expect(routeNotReadyOf(found({ reason: "exited", agent_id: "codex" }), "pc-a")).toBeNull();
    expect(routeNotReadyOf(problem("agent_failed", { reason: "not_logged_in", agent_id: "codex" }), "pc-a")).toBeNull();
  });
});

// Spec: IM-THREAD (Johannes, 30 Nov 11:29): a step the LLM account's limit stopped says which limit and when it is free
// again, on the turn's PC, where signing in with another account is offered.
describe("an agent whose LLM account reached its limit", () => {
  const stopped = (details: ProblemPayload["problem"]["details"]) => ({
    ...problem("agent_failed", details),
    status: 502,
  });

  it("names the limit and its reset as the connector reports them", () => {
    expect(
      routeNotReadyOf(
        stopped({
          reason: "usage_limit",
          limit: "weekly",
          resets_at: "2026-12-01T15:00:00.000Z",
          agent_id: "claude-code",
        }),
        "pc-a",
      ),
    ).toEqual({
      reason: "usage_limit",
      agentId: "claude-code",
      connectorId: "pc-a",
      usageLimit: { limit: "weekly", resetsAt: "2026-12-01T15:00:00.000Z" },
    });
    // calls a limit it doesn't know a usage limit, with no reset where none is reported.
    expect(
      routeNotReadyOf(stopped({ reason: "usage_limit", limit: "monthly", agent_id: "codex" }), "pc-a")?.usageLimit,
    ).toEqual({ limit: "usage", resetsAt: null });
    // keeps the general words where the record names no agent or PC.
    expect(routeNotReadyOf(stopped({ reason: "usage_limit", limit: "weekly" }), "pc-a")).toBeNull();
    expect(routeNotReadyOf(stopped({ reason: "usage_limit", limit: "weekly", agent_id: "codex" }))).toBeNull();
  });
});
