import { describe, expect, it } from "vitest";

import {
  accountOperationMachine,
  isAccountOperationEnd,
  type AccountAction,
  type AccountOperationPhase,
  type AccountOperationState,
} from "../../../src/routes/acp/agentAccount/accountOperation.js";
import { authStatusReportOf } from "../../../src/routes/acp/agentAccount/accountStatus.js";

const states: readonly AccountOperationState[] = ["starting", "awaiting_person", "checking", "succeeded", "failed", "cancelled", "expired"];
const ends: readonly AccountOperationState[] = ["succeeded", "failed", "cancelled", "expired"];

function allowed(action: AccountAction): string[] {
  const machine = accountOperationMachine(action);
  return states.flatMap((from) => states.filter((to) => machine.canTransition(from, to)).map((to) => `${from} → ${to}`));
}

describe("an account operation's states (C1-P1, the transitions agreed with the lead for P2's wire, 7 Nov 08:15)", () => {
  it("never leaves an end and never returns to starting", () => {
    for (const action of ["sign_in", "sign_out", "change_account"] as const) {
      const machine = accountOperationMachine(action);
      for (const end of ends) {
        expect(isAccountOperationEnd(end)).toBe(true);
        expect(states.filter((to) => machine.canTransition(end, to))).toEqual([]);
      }
      for (const from of states) expect(machine.canTransition(from, "starting")).toBe(false);
    }
  });

  it("goes back to awaiting a person after checking only between change_account's sign-out and sign-in", () => {
    const toEnds = (from: string) => ends.map((end) => `${from} → ${end}`);
    const single = ["starting → awaiting_person", "starting → checking", ...toEnds("starting"), "awaiting_person → checking", ...toEnds("awaiting_person"), ...toEnds("checking")];
    expect(allowed("sign_in").sort()).toEqual([...single].sort());
    expect(allowed("sign_out").sort()).toEqual([...single].sort());
    expect(allowed("change_account").sort()).toEqual([...single, "checking → awaiting_person"].sort());
  });

  it("names a reason with every failure and none with any other state (lead, 7 Nov 08:17)", () => {
    const failed: AccountOperationPhase = { state: "failed", failure: "login_failed" };
    const checking: AccountOperationPhase = { state: "checking", failure: null };
    // @ts-expect-error a failure without a reason can't be built
    const unnamed: AccountOperationPhase = { state: "failed", failure: null };
    // @ts-expect-error nor a reason without a failure
    const misnamed: AccountOperationPhase = { state: "succeeded", failure: "not_verified" };
    expect([failed.failure, checking.failure, unnamed.state, misnamed.state]).toEqual(["login_failed", null, "failed", "succeeded"]);
  });
});

describe("the agent's own login report (`_auth/status_update`, both carried adapters)", () => {
  it("takes the account the agent names, and only that", () => {
    // As claude-agent-acp 0.93.0 maps `claude auth status --json` (dist/auth-status.js) and codex-acp 2.2.2 its account.
    expect(authStatusReportOf({ authStatus: { kind: "account", label: "Fake Plan", account: { email: "person@example.invalid", organization: "Fictional Org", plan: "max" } } })).toEqual({
      kind: "signed_in",
      method: "account",
      account: { kind: "reported", email: "person@example.invalid", organization: "Fictional Org", plan: "Fake Plan" },
    });
    expect(authStatusReportOf({ authStatus: { kind: "none", label: "Not logged in" } })).toEqual({ kind: "signed_out" });
    expect(authStatusReportOf({ authStatus: { kind: "api_key", label: "Anthropic API key", detail: "env" } })).toEqual({ kind: "signed_in", method: "api_key", account: { kind: "unknown" } });
  });

  it("claims nothing for a report it can't read, and keeps labels plain and bounded", () => {
    expect(authStatusReportOf({ authStatus: {} })).toBeNull();
    expect(authStatusReportOf(null)).toBeNull();
    expect(authStatusReportOf({ authStatus: { kind: 3 } })).toBeNull();
    const report = authStatusReportOf({ authStatus: { kind: "account", account: { email: `a\u0007b\n${"x".repeat(500)}` } } });
    expect(report?.kind === "signed_in" && report.account.kind === "reported" ? report.account.email : null).toBe(`ab${"x".repeat(198)}`);
  });
});
