import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { parseConfiguration } from "../../../src/config/loadConfiguration.js";
import { silentLogger } from "../../../src/logging/logger.js";
import { agentProfileDirectory } from "../../../src/routes/acp/adapterLaunch.js";
import type { AccountChallenge, AccountPresentation } from "../../../src/routes/acp/agentAccount/accountPresentation.js";
import { AccountOperations } from "../../../src/routes/acp/agentAccount/accountOperations.js";
import type { AccountOperationRequest, RunningAccountOperation } from "../../../src/routes/acp/agentAccount/accountOperation.js";
import { accountScopesFolder, enterScopeTurn, scopeGeneration } from "../../../src/routes/acp/agentAccount/accountScopes.js";
import { readAccountStatus } from "../../../src/routes/acp/agentAccount/accountStatusRead.js";
import { signOutAgentProfile } from "../../../src/routes/acp/agentAccount/profileSignOut.js";
import { resolveAgentTarget } from "../../../src/routes/acp/agentTarget.js";
import { builtInAgentsOffToml, eventually, isProcessAlive, required, temporaryDirectory } from "../../support/fixtures.js";
import { holdLock } from "../../support/heldLock.js";

const fakeAccountAgent = fileURLToPath(new URL("../../fakes/fakeAccountAgent.mjs", import.meta.url));
const personEmail = "own-login@example.invalid";
const signedInEmail = "person@example.invalid";

/**
 * One fictional agent with an account of its own (test/fakes/fakeAccountAgent.mjs): its login is
 * `login.json` in the folder FAKE_AGENT_HOME names, the person's own folder in `extend`, DMW's
 * dedicated one in `dmw_only`. The person is already signed in to their own, beside a settings file.
 */
function setUp(scenario: "program" | "device" | "browser" | "no_logout" | "init_hangs", name: string, profile: "user" | "dedicated" = "user") {
  const directory = temporaryDirectory(`account-${name}`);
  const personal = path.join(directory, "personal");
  fs.mkdirSync(personal);
  fs.writeFileSync(path.join(personal, "login.json"), JSON.stringify({ email: personEmail }));
  fs.writeFileSync(path.join(personal, "settings.json"), "{\"theme\": \"fictional\"}\n");
  const recordFile = path.join(directory, "record.json");
  const settings = path.join(directory, "agent.json");
  fs.writeFileSync(settings, JSON.stringify({ scenario, email: signedInEmail, recordFile, defaultHome: personal }));
  const slash = (file: string) => file.replaceAll("\\", "/");
  const configuration = parseConfiguration(`
[agents.fake]
command = ["${slash(process.execPath)}", "${slash(fakeAccountAgent)}", "${slash(settings)}"]
profile = "${profile}"
profile_environment_variable = "FAKE_AGENT_HOME"
env = { FAKE_AGENT_HOME = "${slash(personal)}" }

${builtInAgentsOffToml}`, "test.toml");
  const dataDirectory = path.join(directory, "data");
  const dedicated = agentProfileDirectory(dataDirectory, "fake");
  const closedIdle: string[] = [];
  const operations = new AccountOperations({
    configuration,
    dataDirectory,
    connectorVersion: "0.0.0-test",
    idleSessions: { closeIdle: (scopeKey) => { closedIdle.push(scopeKey); return Promise.resolve(); } },
    logger: silentLogger,
  });
  const shown: (AccountChallenge | null)[] = [];
  const presentation: AccountPresentation = { show: (challenge) => { shown.push(challenge); } };
  let next = 0;
  const start = (request: Omit<AccountOperationRequest, "operationId" | "agentId">, shownThrough: AccountPresentation | null = presentation) => {
    next += 1;
    return operations.start({ operationId: `operation-${String(next)}`, agentId: "fake", ...request }, shownThrough);
  };
  const running = (request: Omit<AccountOperationRequest, "operationId" | "agentId">): RunningAccountOperation => {
    const started = start(request);
    if (started.kind !== "running") throw new Error(`refused: ${started.refusal} ${started.detail}`);
    return started.operation;
  };
  const loginIn = (folder: string): unknown => (fs.existsSync(path.join(folder, "login.json")) ? JSON.parse(fs.readFileSync(path.join(folder, "login.json"), "utf8")) : null);
  const agent = required(configuration.agents["fake"]);
  const status = (setup: "extend" | "dmw_only", holdLogin = false, signal?: AbortSignal) => {
    const request = { agentId: "fake", agent, setup, dataDirectory, connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000, deadlineMilliseconds: 20_000, ...(holdLogin ? { holdLogin: true as const } : {}), ...(signal === undefined ? {} : { signal }) };
    return readAccountStatus(request);
  };
  const scopeKey = (setup: "extend" | "dmw_only") => {
    const resolved = resolveAgentTarget("fake", agent, setup, dataDirectory);
    if (resolved.kind !== "resolved") throw new Error(resolved.reason);
    return resolved.target.scopeKey;
  };
  const readRecord = (): { loginGrandchildPid?: number; agentPid?: number; initialize?: { clientCapabilities?: Record<string, unknown> } } =>
    (fs.existsSync(recordFile) ? JSON.parse(fs.readFileSync(recordFile, "utf8")) as { loginGrandchildPid?: number; agentPid?: number } : {});
  return { operations, start, running, shown, presentation, personal, dedicated, dataDirectory, loginIn, status, scopeKey, agent, closedIdle, readRecord };
}

describe("signing an agent in and out in a chosen setup, without a console (C1-I1, C1-I3, AP-1)", () => {
  // Spec (plan C1-P1 red outcome P1): login and a no-prompt status check in the selected setup agree;
  // logout removes only that login; the other setup's stays usable; its settings stay byte-identical.
  // A user-profile agent is signed in for DMW-only turns through the operation, no CLI flag.
  it("signs a user-profile agent in and out of its DMW-only setup, leaving the person's own login and settings alone", async () => {
    const test = setUp("program", "two-scopes");
    const settingsBefore = fs.readFileSync(path.join(test.personal, "settings.json"));
    const signIn = test.running({ setup: "dmw_only", action: "sign_in" });
    await eventually(() => { const challenge = signIn.challenge(); return challenge?.kind === "provider_page" && challenge.codeEntry; }, 15_000);
    expect(signIn.challenge()).toEqual({ kind: "provider_page", address: "https://login.fake.example/authorize?state=fictional", code: null, instructions: null, codeEntry: true });
    // Spec (design note I-2; Sol round 1, S2): the login's generation moves before the agent's own
    // step can change it, so even a connector process that dies mid-login leaves no session of
    // the old login to continue.
    expect(scopeGeneration(test.dataDirectory, test.scopeKey("dmw_only"))).toBe(1);
    expect(signIn.enterCode("FAKE-CODE-42")).toBe(true);
    expect(await signIn.ended).toMatchObject({ state: "succeeded", failure: null, account: { kind: "reported", email: signedInEmail } });
    expect(test.loginIn(test.dedicated)).toEqual({ email: signedInEmail });
    expect(test.loginIn(test.personal)).toEqual({ email: personEmail });
    expect(await test.status("dmw_only")).toMatchObject({ kind: "signed_in", account: { email: signedInEmail } });
    expect(await test.status("extend")).toMatchObject({ kind: "signed_in", account: { email: personEmail } });
    // The scopes are two logins, not one.
    expect(test.scopeKey("dmw_only")).not.toBe(test.scopeKey("extend"));

    // DMW's own setup is signed out without asking: no one else shares it.
    const signOut = test.running({ setup: "dmw_only", action: "sign_out" });
    expect(await signOut.ended).toMatchObject({ state: "succeeded", failure: null });
    expect(test.loginIn(test.dedicated)).toBeNull();
    expect(test.loginIn(test.personal)).toEqual({ email: personEmail });
    expect(fs.readFileSync(path.join(test.personal, "settings.json"))).toEqual(settingsBefore);
    expect(await test.status("dmw_only")).toEqual({ kind: "signed_out" });
    // The idle sessions of the login closed before it changed, each time.
    expect(test.closedIdle).toEqual([test.scopeKey("dmw_only"), test.scopeKey("dmw_only")]);
  });

  // Spec (plan C1-P1: signing out of `extend` can sign the person out of other tools sharing that
  // profile, so it needs a local confirmation naming that effect).
  it("asks the person before signing out their own login, and changes nothing without their yes", async () => {
    const test = setUp("program", "confirm");
    const refused = test.start({ setup: "extend", action: "sign_out" }, null);
    expect(refused).toMatchObject({ kind: "refused", refusal: "unsupported" });

    const declined = test.running({ setup: "extend", action: "sign_out" });
    await eventually(() => declined.challenge()?.kind === "confirm");
    expect(declined.challenge()).toEqual({ kind: "confirm", effect: "signs_out_shared_login" });
    expect(declined.snapshot().state).toBe("awaiting_person");
    declined.cancel();
    expect(await declined.ended).toMatchObject({ state: "cancelled", failure: null });
    expect(test.loginIn(test.personal)).toEqual({ email: personEmail });

    const confirmed = test.running({ setup: "extend", action: "sign_out" });
    await eventually(() => confirmed.challenge()?.kind === "confirm");
    expect(confirmed.confirm()).toBe(true);
    expect(await confirmed.ended).toMatchObject({ state: "succeeded" });
    expect(test.loginIn(test.personal)).toBeNull();
  });

  // Spec (plan C1-P1: a fake provider emitting a manual challenge must reach the presentation port
  // and accept its bounded completion; current background drain cannot produce that outcome).
  it("shows an agent's device code and finishes once the person approved it at the provider", async () => {
    const test = setUp("device", "device-code");
    const signIn = test.running({ setup: "dmw_only", action: "sign_in", signInRoute: "code" });
    await eventually(() => signIn.challenge()?.kind === "provider_page" && (signIn.challenge() as { address: string | null }).address !== null, 15_000);
    expect(signIn.challenge()).toEqual({
      kind: "provider_page",
      address: "https://login.fake.example/device",
      code: "FAKE-CODE-42",
      instructions: "Sign in to Fake and enter this code: FAKE-CODE-42",
      codeEntry: false,
    });
    fs.writeFileSync(path.join(test.dedicated, "approved"), "");
    expect(await signIn.ended).toMatchObject({ state: "succeeded", account: { email: signedInEmail } });
    // Once it ended, nothing of it is shown any more.
    expect(test.shown.at(-1)).toBeNull();
  });

  it("lets the agent open the browser itself by default, and shows only that it waits", async () => {
    const test = setUp("device", "browser-route");
    const signIn = test.running({ setup: "dmw_only", action: "sign_in" });
    await eventually(() => signIn.snapshot().state === "awaiting_person", 15_000);
    await eventually(() => signIn.challenge() !== null);
    expect(signIn.challenge()).toEqual({ kind: "provider_page", address: null, code: null, instructions: null, codeEntry: false });
    // URL elicitation was not offered on the default route, so the agent announced no device code.
    expect(test.readRecord().initialize?.clientCapabilities?.["elicitation"]).toBeUndefined();
    fs.writeFileSync(path.join(test.dedicated, "approved"), "");
    expect(await signIn.ended).toMatchObject({ state: "succeeded" });
  });

  // Spec (design note I-4; plan C1-P1 red outcome P1: add descendants witnesses).
  it("ends a sign-in the person cancels with every process it started", async () => {
    const test = setUp("program", "cancel");
    const signIn = test.running({ setup: "dmw_only", action: "sign_in" });
    await eventually(() => test.readRecord().loginGrandchildPid !== undefined, 15_000);
    const grandchild = required(test.readRecord().loginGrandchildPid);
    expect(isProcessAlive(grandchild)).toBe(true);
    signIn.cancel();
    expect(await signIn.ended).toMatchObject({ state: "cancelled", failure: null });
    await eventually(() => !isProcessAlive(grandchild));
    expect(test.loginIn(test.dedicated)).toBeNull();
  });

  // Spec (design note I-4; Sol round 1, S3): an operation ends with every process it started, also
  // one it is still starting when the person cancels.
  it("ends an adapter that is still starting when the operation is cancelled", async () => {
    const test = setUp("init_hangs", "cancel-starting");
    const signOut = test.running({ setup: "dmw_only", action: "sign_out" });
    await eventually(() => test.readRecord().agentPid !== undefined, 15_000);
    const adapter = required(test.readRecord().agentPid);
    signOut.cancel();
    expect(await signOut.ended).toMatchObject({ state: "cancelled", failure: null });
    expect(isProcessAlive(adapter)).toBe(false);
  });

  it("fails as no_method when the agent offers no sign-out, and keeps its login", async () => {
    const test = setUp("no_logout", "no-logout");
    fs.mkdirSync(test.dedicated, { recursive: true });
    fs.writeFileSync(path.join(test.dedicated, "login.json"), JSON.stringify({ email: signedInEmail }));
    const signOut = test.running({ setup: "dmw_only", action: "sign_out" });
    expect(await signOut.ended).toMatchObject({ state: "failed", failure: "no_method" });
    expect(test.loginIn(test.dedicated)).toEqual({ email: signedInEmail });
  });
});

describe("one account operation at a time per login, and none during a DMW turn (design note I-1)", () => {
  it("refuses a second operation on a login while one runs, and answers a repeated ID with the same operation", async () => {
    const test = setUp("program", "serial");
    const first = test.operations.start({ operationId: "op-a", agentId: "fake", setup: "extend", action: "sign_out" }, test.presentation);
    if (first.kind !== "running") throw new Error("the first should run");
    expect(test.operations.start({ operationId: "op-b", agentId: "fake", setup: "extend", action: "sign_in" }, test.presentation)).toMatchObject({ kind: "refused", refusal: "busy" });
    const repeated = test.operations.start({ operationId: "op-a", agentId: "fake", setup: "extend", action: "sign_out" }, test.presentation);
    expect(repeated.kind === "running" ? repeated.operation : null).toBe(first.operation);
    expect(test.operations.start({ operationId: "op-a", agentId: "fake", setup: "dmw_only", action: "sign_out" }, test.presentation)).toMatchObject({ kind: "refused", refusal: "not_available" });
    // A DMW turn waits for it: entering the login while it runs is refused.
    expect(enterScopeTurn(test.dataDirectory, test.scopeKey("extend"))).toEqual({ kind: "busy" });
    // The other setup is another login: free.
    const other = enterScopeTurn(test.dataDirectory, test.scopeKey("dmw_only"));
    expect(other.kind).toBe("entered");
    if (other.kind === "entered") other.turn.leave();
    first.operation.cancel();
    await first.operation.ended;
    const after = enterScopeTurn(test.dataDirectory, test.scopeKey("extend"));
    expect(after.kind).toBe("entered");
    if (after.kind === "entered") after.turn.leave();
  });

  // Spec (P9's Sol round 2, N1; lead, 7 Nov 11:46): a file where DMW's own profile folder belongs
  // makes a status read answer unknown, never throw, and the file stays as it is; P9's start-time
  // migration then defers, so the connector starts. An operation there is refused, not an error.
  it("answers unknown, not an error, when a file sits where DMW's own profile folder belongs", async () => {
    const test = setUp("program", "profile-folder-file");
    fs.mkdirSync(path.dirname(test.dedicated), { recursive: true });
    fs.writeFileSync(test.dedicated, "not a folder");
    expect(await test.status("dmw_only")).toEqual({ kind: "unknown", reason: "unsupported" });
    expect(test.start({ setup: "dmw_only", action: "sign_in" })).toMatchObject({ kind: "refused", refusal: "unsupported" });
    expect(fs.readFileSync(test.dedicated, "utf8")).toBe("not a folder");
  });

  // Spec (P9, 7 Nov 09:42): a status read that holds the login never reads an operation half done,
  // such as a change_account between its sign-out and its sign-in; without holding it, it waits for nothing.
  it("answers busy to a status read that holds the login while an operation changes it", async () => {
    const test = setUp("program", "status-hold");
    const signOut = test.running({ setup: "extend", action: "sign_out" });
    await eventually(() => signOut.challenge()?.kind === "confirm");
    expect(await test.status("extend", true)).toEqual({ kind: "unknown", reason: "busy" });
    expect(await test.status("extend")).toMatchObject({ kind: "signed_in", account: { email: personEmail } });
    signOut.cancel();
    await signOut.ended;
    expect(await test.status("extend", true)).toMatchObject({ kind: "signed_in", account: { email: personEmail } });
  });

  // Spec (P3, 7 Nov 15:23; lead, 15:24): a status read its caller gives up on, as the connector
  // stops before the tray ends it, ends at once with its adapter's process tree, claims nothing,
  // and frees the login it held.
  it("ends a status read and its adapter when its caller aborts it, freeing the login it held", async () => {
    const test = setUp("init_hangs", "status-abort");
    const stop = new AbortController();
    const reading = test.status("dmw_only", true, stop.signal);
    await eventually(() => test.readRecord().agentPid !== undefined, 15_000);
    const adapter = required(test.readRecord().agentPid);
    stop.abort();
    // The adapter would otherwise run until its 10 s start limit.
    await eventually(() => !isProcessAlive(adapter), 5_000);
    expect(await reading).toMatchObject({ kind: "unknown" });
    const turn = enterScopeTurn(test.dataDirectory, test.scopeKey("dmw_only"));
    expect(turn.kind).toBe("entered");
    if (turn.kind === "entered") turn.turn.leave();
  });

  it("reports busy while a DMW turn in another connector process uses the login, and goes ahead once it ended", async () => {
    const test = setUp("program", "busy-turn");
    const turns = path.join(accountScopesFolder(test.dataDirectory), test.scopeKey("dmw_only"), "turns");
    fs.mkdirSync(turns, { recursive: true });
    const otherProcessTurn = await holdLock(path.join(turns, "another-process.lock"));
    try {
      expect(test.start({ setup: "dmw_only", action: "sign_out" })).toMatchObject({ kind: "refused", refusal: "busy" });
    } finally {
      await otherProcessTurn.kill();
    }
    const signOut = test.running({ setup: "dmw_only", action: "sign_out" });
    expect(await signOut.ended).toMatchObject({ state: "succeeded" });
  });

  it("refuses setups an agent doesn't run, never turning one into another", () => {
    const dedicatedOnly = setUp("program", "dedicated-only", "dedicated");
    expect(dedicatedOnly.start({ setup: "extend", action: "sign_in" })).toMatchObject({ kind: "refused", refusal: "unsupported" });
    expect(dedicatedOnly.operations.start({ operationId: "x", agentId: "missing", setup: "dmw_only", action: "sign_in" }, null)).toMatchObject({ kind: "refused", refusal: "not_available" });
  });
});

describe("the uninstall's sign-out of a DMW-only profile (P5)", () => {
  it("signs out the dedicated login only, and says so", async () => {
    const test = setUp("program", "profile-sign-out");
    fs.mkdirSync(test.dedicated, { recursive: true });
    fs.writeFileSync(path.join(test.dedicated, "login.json"), JSON.stringify({ email: signedInEmail }));
    const outcome = await signOutAgentProfile({ agentId: "fake", agent: test.agent, dataDirectory: test.dataDirectory, setup: "dmw_only", connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000 });
    expect(outcome).toEqual({ kind: "signed_out" });
    expect(test.loginIn(test.dedicated)).toBeNull();
    expect(test.loginIn(test.personal)).toEqual({ email: personEmail });
  });

  // Spec (C1 lead, 7 Nov 16:53, from P6's packaged lane dmw-gate-packaged-9201315a-acfe step 7; design note
  // E-1): an agent whose program isn't on the PC can't sign itself out. Its DMW-only folder holding no file
  // holds no login, so it may go; one holding any file or link, whatever it is, stays for a retry.
  it("lets a missing agent's DMW-only folder go when it holds no file, and keeps it when it holds any file or link", async () => {
    const dataDirectory = path.join(temporaryDirectory("profile-sign-out-missing"), "data");
    const agent = required(parseConfiguration(`[agents.missing]
command = ["dmw-test-agent-program-that-is-not-installed", "acp"]
profile = "dedicated"
profile_environment_variable = "MISSING_AGENT_HOME"

${builtInAgentsOffToml}`, "test.toml").agents["missing"]);
    const folder = agentProfileDirectory(dataDirectory, "missing");
    const signOut = () => signOutAgentProfile({ agentId: "missing", agent, dataDirectory, setup: "dmw_only", connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000 });
    fs.mkdirSync(path.join(folder, "empty-subfolder"), { recursive: true });
    expect(await signOut()).toEqual({ kind: "files_only" });
    const elsewhere = temporaryDirectory("profile-sign-out-elsewhere");
    fs.symlinkSync(elsewhere, path.join(folder, "empty-subfolder", "linked"), "junction");
    expect(await signOut()).toEqual({ kind: "not_signed_out", reason: "no_sign_out" });
    fs.rmSync(path.join(folder, "empty-subfolder", "linked"));
    fs.writeFileSync(path.join(folder, "empty-subfolder", "state"), "");
    expect(await signOut()).toEqual({ kind: "not_signed_out", reason: "no_sign_out" });
  });

  it("keeps the folder for a retry when it can't tell the agent, and reports busy while a turn uses the login", async () => {
    const test = setUp("program", "profile-sign-out-refused");
    expect(await signOutAgentProfile({ agentId: "gone", agent: null, dataDirectory: test.dataDirectory, setup: "dmw_only", connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000 })).toEqual({ kind: "not_signed_out", reason: "unknown_agent" });
    const turn = enterScopeTurn(test.dataDirectory, test.scopeKey("dmw_only"));
    try {
      expect(await signOutAgentProfile({ agentId: "fake", agent: test.agent, dataDirectory: test.dataDirectory, setup: "dmw_only", connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000 })).toEqual({ kind: "not_signed_out", reason: "busy" });
    } finally {
      if (turn.kind === "entered") turn.turn.leave();
    }
  });
});
