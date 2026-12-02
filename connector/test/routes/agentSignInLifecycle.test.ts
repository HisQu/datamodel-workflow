import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { signInAgent, type SignInOptions } from "../../src/routes/acp/agentSignIn.js";
import { eventually, isProcessAlive, required, temporaryDirectory, testConfiguration, useFakeAgent } from "../support/fixtures.js";

function setUp(scenario: string) {
  const directory = temporaryDirectory(`sign-in-${scenario}`);
  const recordFile = path.join(directory, "record.json");
  useFakeAgent(scenario, recordFile);
  const agent = required(testConfiguration().agents["fake"], "fake agent");
  const cancel = new AbortController();
  const options: SignInOptions = {
    dataDirectory: directory,
    connectorVersion: "0.0.0-test",
    initializeTimeoutMilliseconds: 10_000,
    loginTimeoutMilliseconds: 60_000,
    presentation: "background",
    signal: cancel.signal,
  };
  const readRecord = (): { loginGrandchildPid?: number } => (fs.existsSync(recordFile) ? (JSON.parse(fs.readFileSync(recordFile, "utf8")) as { loginGrandchildPid?: number }) : {});
  return { agent, cancel, options, readRecord };
}

describe("a login has an owner (F49): it ends with every process it started", () => {
  it("ends the agent's login program and its children when cancelled", async () => {
    const test = setUp("login_program");
    const signingIn = signInAgent("fake", test.agent, test.options);
    await eventually(() => test.readRecord().loginGrandchildPid !== undefined, 15_000);
    const grandchild = required(test.readRecord().loginGrandchildPid, "login grandchild PID");
    expect(isProcessAlive(grandchild)).toBe(true);
    test.cancel.abort();
    expect(await signingIn).toEqual({ kind: "failed", cause: "cancelled", detail: "the login was cancelled" });
    await eventually(() => !isProcessAlive(grandchild));
  });

  it("ends a login the agent runs itself, and one cancelled before it began, without an unhandled rejection", async () => {
    const test = setUp("login_agent");
    const signingIn = signInAgent("fake", test.agent, test.options);
    setTimeout(() => { test.cancel.abort(); }, 1500);
    expect(await signingIn).toEqual({ kind: "failed", cause: "cancelled", detail: "the login was cancelled" });

    const early = setUp("login_agent");
    early.cancel.abort();
    expect(await signInAgent("fake", early.agent, early.options)).toEqual({ kind: "failed", cause: "cancelled", detail: "the login was cancelled" });
  });

  it("ends when the time for the browser is up", async () => {
    const test = setUp("login_agent");
    expect(await signInAgent("fake", test.agent, { ...test.options, loginTimeoutMilliseconds: 1000 })).toEqual({ kind: "failed", cause: "timed_out", detail: "the login was not finished in time" });
  });
});
