import path from "node:path";

import { describe, expect, it } from "vitest";

import { AgentAccounts, type AccountEvidence } from "../../src/capabilities/agentAccounts.js";
import { temporaryDirectory } from "../support/fixtures.js";

/** A prompt the agent answered, and a session it refused for a login: the agent's own answers. */
const promptAnswered: AccountEvidence = { call: "session/prompt", outcome: "answered" };
const refusedForLogin: AccountEvidence = { call: "session/new", outcome: "auth_required" };

/** A failed operation of the agent "fake", as the runtime's agent control ends one. */
function failed(accounts: AgentAccounts, operation: "sign_in" | "sign_out", cause: Parameters<AgentAccounts["operationEnded"]>[1]) {
  accounts.operationStarted("fake", operation);
  accounts.operationEnded("fake", cause);
}

// Spec: connector.md, agent account state (orchestrator, 30 Nov, after Sol rounds 1 to 5; Johannes 16:26: no patchwork
// of fixes). One owner holds each agent's account state; only the agent's own answers and DMW's operations move it.
describe("an agent's account state (IM-CONNECTORS)", () => {
  it("knows nothing of a login until the agent's own answer shows one", () => {
    const accounts = new AgentAccounts(null);
    expect(accounts.state("fake")).toEqual({ kind: "unknown" });
    expect(accounts.needsSignIn("fake")).toBe(false);
    accounts.beginCheck("fake").observe(refusedForLogin);
    expect(accounts.state("fake")).toEqual({ kind: "needs_sign_in" });
    accounts.beginCheck("fake").observe(promptAnswered);
    expect(accounts.state("fake")).toEqual({ kind: "signed_in" });
  });

  it("keeps a failed operation until a check shows the login it meant to reach, whatever came before", () => {
    const accounts = new AgentAccounts(null);
    // Signed in when last checked, then signed out from outside: that old answer decides nothing now (Sol round 4).
    accounts.beginCheck("fake").observe(promptAnswered);
    failed(accounts, "sign_in", "sign_in_failed");
    expect(accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_in_failed" });
    expect(accounts.needsSignIn("fake")).toBe(true);
    // Still signed out: what the failure already says.
    accounts.beginCheck("fake").observe(refusedForLogin);
    expect(accounts.failure("fake")).toBe("sign_in_failed");
    // Signed in in a terminal (Sol round 3): the failure ends, and a later sign-out from outside does not bring it back.
    accounts.beginCheck("fake").observe(promptAnswered);
    accounts.beginCheck("fake").observe(refusedForLogin);
    expect(accounts.state("fake")).toEqual({ kind: "needs_sign_in" });
  });

  // Sol round 5, first finding: a turn's answer arriving late, from before a sign-out failed, ends nothing.
  it("ignores a check begun before a sign-in or sign-out began or ended", () => {
    const accounts = new AgentAccounts(null);
    const begunBefore = accounts.beginCheck("fake");
    failed(accounts, "sign_out", "sign_out_failed");
    begunBefore.observe(refusedForLogin);
    expect(accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_failed" });
    // While an operation runs, it alone moves the state.
    accounts.operationStarted("fake", "sign_in");
    accounts.beginCheck("fake").observe(refusedForLogin);
    expect(accounts.state("fake")).toEqual({ kind: "signing_in" });
  });

  // Sol rounds 2 and 5: a restart keeps a failure, and `initialize` alone never ends it, since it is no check.
  it("keeps only failed operations across a restart, until the next operation or a check ends them", () => {
    const file = path.join(temporaryDirectory("agent-accounts"), "account-changes.json");
    const before = new AgentAccounts(file);
    failed(before, "sign_out", "sign_out_unsupported");
    before.beginCheck("other").observe(promptAnswered);

    const after = new AgentAccounts(file);
    expect(after.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_unsupported" });
    expect(after.state("other")).toEqual({ kind: "unknown" });
    after.operationStarted("fake", "sign_out");
    after.operationEnded("fake", "needs_sign_in");
    expect(new AgentAccounts(file).state("fake")).toEqual({ kind: "unknown" });
  });

  // Sol round 6: one rule, here, decides what an ACP outcome proves; the probe and the turns only hand it over.
  it.each<[string, AccountEvidence, string]>([
    ["initialize, answered", { call: "initialize", outcome: "answered" }, "unknown"],
    ["initialize, refused for a login", { call: "initialize", outcome: "auth_required" }, "unknown"],
    ["a session that opens, the agent reporting no login of its own", { call: "session/new", outcome: "answered", authStatus: null }, "unknown"],
    ["a session that opens, the agent reporting its login", { call: "session/new", outcome: "answered", authStatus: "signed_in" }, "signed_in"],
    ["a session that opens, the agent reporting none", { call: "session/new", outcome: "answered", authStatus: "none" }, "needs_sign_in"],
    ["a session refused for a login", { call: "session/new", outcome: "auth_required" }, "needs_sign_in"],
    ["a prompt answered", { call: "session/prompt", outcome: "answered" }, "signed_in"],
    ["a prompt ended at a Stop", { call: "session/prompt", outcome: "cancelled" }, "unknown"],
    ["a prompt that failed, whatever its words (a 401 in the text)", { call: "session/prompt", outcome: "failed" }, "unknown"],
  ])("takes from %s: %s", (_name, evidence, state) => {
    const accounts = new AgentAccounts(null);
    accounts.beginCheck("fake").observe(evidence);
    expect(accounts.state("fake").kind).toBe(state);
  });

  // Sol round 6: per agent, evidence from a check begun before the last one that counted is void.
  it("takes two checks that end out of order in the order they began", () => {
    const accounts = new AgentAccounts(null);
    const earlier = accounts.beginCheck("fake");
    const later = accounts.beginCheck("fake");
    later.observe(promptAnswered);
    earlier.observe(refusedForLogin);
    expect(accounts.state("fake")).toEqual({ kind: "signed_in" });
  });

  // Sol round 6: after a restart, an `initialize` refused for a login ends no kept failure; a prompt's 401 words neither.
  it("keeps a failed sign-out across a restart through an initialize refusal and a prompt's 401 text", () => {
    const file = path.join(temporaryDirectory("agent-accounts-evidence"), "account-changes.json");
    failed(new AgentAccounts(file), "sign_out", "sign_out_failed");
    const after = new AgentAccounts(file);
    after.beginCheck("fake").observe({ call: "initialize", outcome: "auth_required" });
    after.beginCheck("fake").observe({ call: "session/prompt", outcome: "failed" });
    expect(after.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_failed" });
    after.beginCheck("fake").observe(refusedForLogin);
    expect(after.state("fake")).toEqual({ kind: "needs_sign_in" });
  });

  it("returns to unknown when an operation is ended on purpose", () => {
    const accounts = new AgentAccounts(null);
    failed(accounts, "sign_in", "cancelled");
    expect(accounts.state("fake")).toEqual({ kind: "unknown" });
  });
});
