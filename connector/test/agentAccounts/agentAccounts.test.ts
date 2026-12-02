import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { AgentAccounts, type AccountEvidence, type AccountOperation, type AccountOperationEnd, type AccountOperationStep } from "../../src/agentAccounts/agentAccounts.js";
import type { Logger } from "../../src/logging/logger.js";
import { required, temporaryDirectory, testConfiguration } from "../support/fixtures.js";

/** A prompt the agent answered, and a session it refused for a login: the agent's own answers. */
const promptAnswered: AccountEvidence = { call: "session/prompt", outcome: "answered" };
const refusedForLogin: AccountEvidence = { call: "session/new", outcome: "auth_required" };

/** The agent "fake" on the person's own profile, so it has both logins: its own (`extend`) and DMW's (`dmw_only`). */
function agents() {
  const fake = required(testConfiguration().agents["fake"], "fake agent");
  expect(fake.profile).toBe("user");
  return { fake };
}

/** A step that ends as `end` at once. */
function endingAs(operation: AccountOperation, end: AccountOperationEnd): AccountOperationStep {
  return { operation, run: () => Promise.resolve(end) };
}

/** A step that runs until it is cancelled, as a login waiting for the browser; `began` settles once it runs. */
function waiting(operation: AccountOperation): AccountOperationStep & { readonly ran: boolean; readonly began: Promise<void> } {
  let ran = false;
  let begin = (): void => undefined;
  const began = new Promise<void>((resolve) => { begin = resolve; });
  return {
    operation,
    get ran() { return ran; },
    began,
    run: (signal) => {
      ran = true;
      begin();
      return new Promise((resolve) => { signal.addEventListener("abort", () => { resolve("cancelled"); }, { once: true }); });
    },
  };
}

async function ended(accounts: AgentAccounts, first: AccountOperationStep, then?: AccountOperationStep): Promise<AccountOperationEnd> {
  const start = accounts.start("fake", first, then);
  if (start.kind !== "started") throw new Error(`not started: ${start.kind}`);
  return start.ended;
}

// Spec: connector.md TA-5b (orchestrator, 30 Nov and 2 Dec, M5; Johannes 16:26: no patchwork of fixes). One owner holds
// each agent login's account state and runs its sign-ins and sign-outs; only the agent's own answers and those move it.
describe("an agent login's account state (IM-CONNECTORS)", () => {
  it("knows nothing of a login until the agent's own answer shows one", () => {
    const accounts = new AgentAccounts(agents(), null);
    expect(accounts.state("fake").kind).toBe("unknown");
    expect(accounts.needsSignIn("fake")).toBe(false);
    accounts.beginCheck("fake").observe(refusedForLogin);
    expect(accounts.state("fake").kind).toBe("needs_sign_in");
    accounts.beginCheck("fake").observe(promptAnswered);
    expect(accounts.state("fake").kind).toBe("signed_in");
  });

  // The routed finding of 2 Dec: one state per agent let a turn on DMW's own folder sign the person's login out.
  it("keeps the person's own login signed in when a DMW-only session is refused for a login", () => {
    const accounts = new AgentAccounts(agents(), null);
    accounts.beginCheck("fake").observe(promptAnswered);
    accounts.beginCheck("fake", "dmw_only").observe(refusedForLogin);
    expect(accounts.state("fake").kind).toBe("signed_in");
    expect(accounts.needsSignIn("fake")).toBe(false);
    expect(accounts.state("fake", "dmw_only").kind).toBe("needs_sign_in");
  });

  it("runs one sign-in or sign-out at a time: a second start is busy until the first has ended", async () => {
    const accounts = new AgentAccounts(agents(), null);
    const first = accounts.start("fake", waiting("sign_in"));
    expect(first.kind).toBe("started");
    expect(accounts.state("fake").kind).toBe("signing_in");
    expect(accounts.start("fake", endingAs("sign_out", "needs_sign_in")).kind).toBe("busy");
    expect(accounts.start("fake", endingAs("sign_in", "signed_in")).kind).toBe("busy");
    accounts.cancel("fake");
    expect(first.kind === "started" ? await first.ended : null).toBe("cancelled");
    expect(accounts.state("fake").kind).toBe("unknown");
    expect(await ended(accounts, endingAs("sign_in", "signed_in"))).toBe("signed_in");
  });

  it("changes the account as one operation: the sign-in follows the sign-out with no moment between them", async () => {
    const accounts = new AgentAccounts(agents(), null);
    const seen: string[] = [];
    accounts.onChange(() => { seen.push(accounts.state("fake").kind); });
    const signIn = waiting("sign_in");
    const start = accounts.start("fake", endingAs("sign_out", "needs_sign_in"), signIn);
    await signIn.began;
    expect(seen).toEqual(["signing_out", "signing_in"]);
    expect(accounts.start("fake", endingAs("sign_in", "signed_in")).kind).toBe("busy");
    accounts.cancel("fake");
    expect(start.kind === "started" ? await start.ended : null).toBe("cancelled");
  });

  it("signs in nobody after a sign-out that failed, and keeps why", async () => {
    const accounts = new AgentAccounts(agents(), null);
    const signIn = waiting("sign_in");
    expect(await ended(accounts, endingAs("sign_out", "sign_out_unsupported"), signIn)).toBe("sign_out_unsupported");
    expect(signIn.ran).toBe(false);
    expect(accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_unsupported" });
  });

  // M5 review r1: a step that throws before it returns its promise, as a failed log write, ends the same way.
  it.each<[string, () => Promise<AccountOperationEnd>]>([
    ["rejects", () => Promise.reject(new Error("adapter did not start"))],
    ["throws at once", () => { throw new Error("the log could not be written"); }],
  ])("says an operation failed when its step %s, so no login stays signing in", async (_name, run) => {
    const accounts = new AgentAccounts(agents(), null);
    expect(await ended(accounts, { operation: "sign_in", run })).toBe("sign_in_failed");
    expect(accounts.failure("fake")).toBe("sign_in_failed");
    expect(accounts.start("fake", endingAs("sign_in", "signed_in")).kind).toBe("started");
  });

  // M5 fix check: a log that keeps failing, shared by the step and its connector, never keeps a login busy.
  it("settles a failed step even when every log write throws", async () => {
    const failingLog: Logger = { log: () => { throw new Error("the log could not be written"); }, child: () => failingLog };
    const accounts = new AgentAccounts(agents(), null, failingLog);
    const run = (): Promise<AccountOperationEnd> => { failingLog.log("info", "agent_sign_in_started"); return Promise.resolve("signed_in"); };
    expect(await ended(accounts, { operation: "sign_in", run })).toBe("sign_in_failed");
    expect(accounts.start("fake", endingAs("sign_out", "needs_sign_in")).kind).toBe("started");
  });

  // M5 review r1: turned off, the agent's operation ends on whichever login it runs, also after its profile changed.
  it("ends a running operation on either login when the agent is turned off", async () => {
    const configured = agents();
    const accounts = new AgentAccounts(configured, null);
    const start = accounts.start("fake", waiting("sign_in"));
    Object.assign(configured, { fake: { ...configured.fake, profile: "dedicated", profile_environment_variable: "FAKE_AGENT_HOME" } });
    accounts.cancel("fake");
    expect(start.kind === "started" ? await start.ended : null).toBe("cancelled");
  });

  it("closes when the connector stops: running operations end, and nothing starts or counts after", async () => {
    const accounts = new AgentAccounts(agents(), null);
    const start = accounts.start("fake", waiting("sign_in"));
    await accounts.close();
    expect(start.kind === "started" ? await start.ended : null).toBe("cancelled");
    expect(accounts.state("fake").kind).toBe("closed");
    expect(accounts.start("fake", endingAs("sign_in", "signed_in")).kind).toBe("not_available");
    accounts.beginCheck("fake").observe(promptAnswered);
    expect(accounts.state("fake").kind).toBe("closed");
  });

  it("keeps a failed operation until a check shows the login it meant to reach, whatever came before", async () => {
    const accounts = new AgentAccounts(agents(), null);
    // Signed in when last checked, then signed out from outside: that old answer decides nothing now (Sol round 4).
    accounts.beginCheck("fake").observe(promptAnswered);
    await ended(accounts, endingAs("sign_in", "sign_in_failed"));
    expect(accounts.needsSignIn("fake")).toBe(true);
    // Still signed out: what the failure already says.
    accounts.beginCheck("fake").observe(refusedForLogin);
    expect(accounts.failure("fake")).toBe("sign_in_failed");
    // Signed in in a terminal (Sol round 3): the failure ends, and a later sign-out from outside does not bring it back.
    accounts.beginCheck("fake").observe(promptAnswered);
    accounts.beginCheck("fake").observe(refusedForLogin);
    expect(accounts.state("fake").kind).toBe("needs_sign_in");
  });

  // Sol round 5: a turn's answer arriving late, from before a sign-out failed, ends nothing; while one runs, it alone moves the state.
  it("ignores a check begun before a sign-in or sign-out began or ended, and every check while one runs", async () => {
    const accounts = new AgentAccounts(agents(), null);
    const begunBefore = accounts.beginCheck("fake");
    await ended(accounts, endingAs("sign_out", "sign_out_failed"));
    begunBefore.observe(refusedForLogin);
    expect(accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_failed" });
    accounts.start("fake", waiting("sign_in"));
    accounts.beginCheck("fake").observe(refusedForLogin);
    expect(accounts.state("fake").kind).toBe("signing_in");
    await accounts.close();
  });

  // Sol rounds 2 and 5: a restart keeps a failure, and `initialize` alone never ends it, since it is no check.
  it("keeps only failed operations across a restart, per login, until the next operation or a check ends them", async () => {
    const file = path.join(temporaryDirectory("agent-accounts"), "account-changes.json");
    const before = new AgentAccounts(agents(), file);
    await ended(before, endingAs("sign_out", "sign_out_unsupported"));
    before.beginCheck("fake", "dmw_only").observe(promptAnswered);

    const after = new AgentAccounts(agents(), file);
    expect(after.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_unsupported" });
    expect(after.state("fake", "dmw_only").kind).toBe("unknown");
    after.beginCheck("fake").observe({ call: "initialize", outcome: "auth_required" });
    expect(after.failure("fake")).toBe("sign_out_unsupported");
    await ended(after, endingAs("sign_out", "needs_sign_in"));
    expect(new AgentAccounts(agents(), file).state("fake").kind).toBe("unknown");
  });

  // M5 review r1: 0.1.15's file kept one failure per agent; the logins it meant are checked again instead.
  it("starts unknown from a failure file 0.1.15 kept, so its logins are checked again", () => {
    const file = path.join(temporaryDirectory("agent-accounts-first-format"), "account-changes.json");
    fs.writeFileSync(file, JSON.stringify({ format: "dmw-account-changes/1", failures: { fake: "sign_in_timed_out" } }), "utf8");
    expect(new AgentAccounts(agents(), file).state("fake").kind).toBe("unknown");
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
    const accounts = new AgentAccounts(agents(), null);
    accounts.beginCheck("fake").observe(evidence);
    expect(accounts.state("fake").kind).toBe(state);
  });

  // Sol round 6: per login, evidence from a check begun before the last one that counted is void.
  it("takes two checks that end out of order in the order they began", () => {
    const accounts = new AgentAccounts(agents(), null);
    const earlier = accounts.beginCheck("fake");
    const later = accounts.beginCheck("fake");
    later.observe(promptAnswered);
    earlier.observe(refusedForLogin);
    expect(accounts.state("fake").kind).toBe("signed_in");
  });
});
