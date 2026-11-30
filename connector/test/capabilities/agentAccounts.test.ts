import path from "node:path";

import { describe, expect, it } from "vitest";

import { AgentAccounts } from "../../src/capabilities/agentAccounts.js";
import { temporaryDirectory } from "../support/fixtures.js";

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
    accounts.beginCheck("fake").observe("needs_sign_in");
    expect(accounts.state("fake")).toEqual({ kind: "needs_sign_in" });
    accounts.beginCheck("fake").observe("signed_in");
    expect(accounts.state("fake")).toEqual({ kind: "signed_in" });
  });

  it("keeps a failed operation until a check shows the login it meant to reach, whatever came before", () => {
    const accounts = new AgentAccounts(null);
    // Signed in when last checked, then signed out from outside: that old answer decides nothing now (Sol round 4).
    accounts.beginCheck("fake").observe("signed_in");
    failed(accounts, "sign_in", "sign_in_failed");
    expect(accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_in_failed" });
    expect(accounts.needsSignIn("fake")).toBe(true);
    // Still signed out: what the failure already says.
    accounts.beginCheck("fake").observe("needs_sign_in");
    expect(accounts.failure("fake")).toBe("sign_in_failed");
    // Signed in in a terminal (Sol round 3): the failure ends, and a later sign-out from outside does not bring it back.
    accounts.beginCheck("fake").observe("signed_in");
    accounts.beginCheck("fake").observe("needs_sign_in");
    expect(accounts.state("fake")).toEqual({ kind: "needs_sign_in" });
  });

  // Sol round 5, first finding: a turn's answer arriving late, from before a sign-out failed, ends nothing.
  it("ignores a check begun before a sign-in or sign-out began or ended", () => {
    const accounts = new AgentAccounts(null);
    const begunBefore = accounts.beginCheck("fake");
    failed(accounts, "sign_out", "sign_out_failed");
    begunBefore.observe("needs_sign_in");
    expect(accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_failed" });
    // While an operation runs, it alone moves the state.
    accounts.operationStarted("fake", "sign_in");
    accounts.beginCheck("fake").observe("needs_sign_in");
    expect(accounts.state("fake")).toEqual({ kind: "signing_in" });
  });

  // Sol rounds 2 and 5: a restart keeps a failure, and `initialize` alone never ends it, since it is no check.
  it("keeps only failed operations across a restart, until the next operation or a check ends them", () => {
    const file = path.join(temporaryDirectory("agent-accounts"), "account-changes.json");
    const before = new AgentAccounts(file);
    failed(before, "sign_out", "sign_out_unsupported");
    before.beginCheck("other").observe("signed_in");

    const after = new AgentAccounts(file);
    expect(after.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_unsupported" });
    expect(after.state("other")).toEqual({ kind: "unknown" });
    after.operationStarted("fake", "sign_out");
    after.operationEnded("fake", "needs_sign_in");
    expect(new AgentAccounts(file).state("fake")).toEqual({ kind: "unknown" });
  });

  it("returns to unknown when an operation is ended on purpose", () => {
    const accounts = new AgentAccounts(null);
    failed(accounts, "sign_in", "cancelled");
    expect(accounts.state("fake")).toEqual({ kind: "unknown" });
  });
});
