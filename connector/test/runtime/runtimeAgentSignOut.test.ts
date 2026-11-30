import fs from "node:fs";
import path from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import type { CapabilityReporter } from "../../src/capabilities/capabilityReporter.js";
import type { ConnectorConfiguration } from "../../src/config/loadConfiguration.js";
import { silentLogger } from "../../src/logging/logger.js";
import { PinnedDownloads } from "../../src/packaged/pinnedDownloads.js";
import { RuntimeAgentControl } from "../../src/runtime/runtimeAgentControl.js";
import { eventually, required, temporaryDirectory, testConfiguration, useFakeAgent } from "../support/fixtures.js";

const controls: RuntimeAgentControl[] = [];
afterEach(async () => { await Promise.all(controls.splice(0).map((control) => control.stop())); });

/** The running connector's agent control with the scripted fake agent, as `profile` sets it up; `directory` again for a restart. */
function setUp(scenario: string, profile: "user" | "dedicated", directory = temporaryDirectory(`agent-sign-out-${scenario}`)) {
  const file = path.join(directory, "connector.toml");
  fs.writeFileSync(file, "", "utf8");
  const recordFile = path.join(directory, "record.json");
  useFakeAgent(scenario, recordFile);
  const configuration: ConnectorConfiguration = testConfiguration();
  const fake = required(configuration.agents["fake"], "fake agent");
  configuration.agents["fake"] = profile === "user" ? fake : { ...fake, profile: "dedicated", profile_environment_variable: "FAKE_AGENT_HOME" };
  const rechecked: string[] = [];
  const reporter = { onChange: () => undefined, reportedStateChanged: () => undefined, recheckAgent: (agentId: string) => { rechecked.push(agentId); return Promise.resolve(); } } as unknown as CapabilityReporter;
  const control = new RuntimeAgentControl({
    configuration,
    configurationFile: file,
    serverDirectory: directory,
    signIn: { dataDirectory: directory, connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000 },
    downloads: new PinnedDownloads({ logger: silentLogger }),
    logger: silentLogger,
  });
  control.attach(reporter);
  controls.push(control);
  const readRecord = (): Record<string, unknown> => (fs.existsSync(recordFile) ? (JSON.parse(fs.readFileSync(recordFile, "utf8")) as Record<string, unknown>) : {});
  return { control, rechecked, readRecord, directory };
}

describe("signing an agent out or changing its account, as the web app asks (IM-CONNECTORS)", () => {
  it("never signs out the person's own login unless the request says they were told so", async () => {
    const test = setUp("complete", "user");
    expect(test.control.signOut({ agent_id: "fake", action: "sign_out", own_login: false })).toBe("own_login");
    // Refused before anything ran: the agent was not even started.
    expect(test.readRecord()).toEqual({});

    expect(test.control.signOut({ agent_id: "fake", action: "sign_out", own_login: true })).toBe("started");
    await eventually(() => test.rechecked.includes("fake"), 15_000);
    expect(test.readRecord()["logout"]).toBeDefined();
  });

  it("signs DMW's own profile out without asking, and then checks the agent again", async () => {
    const test = setUp("complete", "dedicated");
    expect(test.control.signOut({ agent_id: "fake", action: "sign_out", own_login: false })).toBe("started");
    await eventually(() => test.rechecked.includes("fake"), 15_000);
    expect(test.readRecord()["logout"]).toBeDefined();
    // A sign-out alone starts no login.
    expect(test.readRecord()["authenticate"]).toBeUndefined();
  });

  it("changes the account: its own login starts once it signed out, and nothing else starts meanwhile", async () => {
    const test = setUp("login_agent", "dedicated");
    expect(test.control.signOut({ agent_id: "fake", action: "change_account", own_login: false })).toBe("started");
    expect(test.control.signOut({ agent_id: "fake", action: "sign_out", own_login: false })).toBe("busy");
    expect(test.control.signIn("fake")).toBe("already_open");
    await eventually(() => test.readRecord()["authenticate"] === true, 15_000);
    // The login waits for the browser; the agent is still busy with it.
    expect(test.control.signOut({ agent_id: "fake", action: "sign_out", own_login: false })).toBe("busy");
  });

  it("signs in nobody after an agent that could not sign out", async () => {
    const test = setUp("no_logout", "dedicated");
    expect(test.control.signOut({ agent_id: "fake", action: "change_account", own_login: false })).toBe("started");
    await eventually(() => test.rechecked.includes("fake"), 15_000);
    expect(test.control.signOut({ agent_id: "fake", action: "sign_out", own_login: false })).toBe("started");
    expect(test.readRecord()["authenticate"]).toBeUndefined();
  });

  // Spec: the orchestrator, 30 Nov (Sol r1 S3; Johannes 13:37 "can we pls do thigns properly the first time?"):
  // a sign-in or sign-out that fails says why on the card; the next one starts afresh.
  it("keeps why its last sign-out or sign-in failed, until the next one starts", async () => {
    const test = setUp("no_logout", "dedicated");
    expect(test.control.accountChangeFailed("fake")).toBeNull();
    expect(test.control.signOut({ agent_id: "fake", action: "sign_out", own_login: false })).toBe("started");
    await eventually(() => test.control.accountChangeFailed("fake") !== null, 15_000);
    expect(test.control.accountChangeFailed("fake")).toBe("sign_out_unsupported");
    // The fake agent announces no sign-in method DMW can start.
    expect(test.control.signIn("fake")).toBe("started");
    expect(test.control.accountChangeFailed("fake")).toBeNull();
    await eventually(() => test.control.accountChangeFailed("fake") !== null, 15_000);
    expect(test.control.accountChangeFailed("fake")).toBe("sign_in_unsupported");
  });

  it("says a sign-out or sign-in failed when the agent does not even start", async () => {
    const test = setUp("exit_before_initialize", "dedicated");
    expect(test.control.signOut({ agent_id: "fake", action: "change_account", own_login: false })).toBe("started");
    await eventually(() => test.control.accountChangeFailed("fake") !== null, 15_000);
    expect(test.control.accountChangeFailed("fake")).toBe("sign_out_failed");
    expect(test.control.signIn("fake")).toBe("started");
    await eventually(() => test.control.accountChangeFailed("fake") !== null, 15_000);
    expect(test.control.accountChangeFailed("fake")).toBe("sign_in_failed");
  });

  // Spec: the orchestrator, 30 Nov (Sol round 2): an agent whose adapter ends midway through its sign-out still
  // says why after the connector restarts, until the next sign-in or sign-out starts.
  it("still says why its sign-out failed after the connector restarts, until the next one starts", async () => {
    const before = setUp("logout_crashes", "dedicated");
    expect(before.control.signOut({ agent_id: "fake", action: "sign_out", own_login: false })).toBe("started");
    await eventually(() => before.control.accountChangeFailed("fake") !== null, 15_000);
    expect(before.readRecord()["logout"]).toBeDefined();
    expect(before.control.accountChangeFailed("fake")).toBe("sign_out_failed");
    await before.control.stop();

    const after = setUp("login_agent", "dedicated", before.directory);
    expect(after.control.accountChangeFailed("fake")).toBe("sign_out_failed");
    expect(after.control.signIn("fake")).toBe("started");
    expect(after.control.accountChangeFailed("fake")).toBeNull();
    // Cleared for good: a further restart reports none either.
    expect(setUp("login_agent", "dedicated", before.directory).control.accountChangeFailed("fake")).toBeNull();
  });

  it("answers not_available for an agent that isn't on this PC", () => {
    const test = setUp("complete", "dedicated");
    expect(test.control.signOut({ agent_id: "nobody", action: "sign_out", own_login: true })).toBe("not_available");
  });
});
