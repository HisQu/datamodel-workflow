import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { agentProfileDirectory } from "../../src/routes/acp/adapterLaunch.js";
import { signOutAgent, type SignOutOptions } from "../../src/routes/acp/agentSignOut.js";
import { required, temporaryDirectory, testConfiguration, useFakeAgent } from "../support/fixtures.js";

/** The fake agent on DMW's own profile: its login lives in its folder under the connector's data folder. */
function setUp(scenario: string) {
  const directory = temporaryDirectory(`sign-out-${scenario}`);
  const recordFile = path.join(directory, "record.json");
  useFakeAgent(scenario, recordFile);
  const fake = required(testConfiguration().agents["fake"], "fake agent");
  const agent = { ...fake, profile: "dedicated" as const, profile_environment_variable: "FAKE_AGENT_HOME" };
  const options: SignOutOptions = { dataDirectory: directory, connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000, signOutTimeoutMilliseconds: 10_000 };
  const readRecord = (): { logout?: { home: string | null } } => (fs.existsSync(recordFile) ? (JSON.parse(fs.readFileSync(recordFile, "utf8")) as { logout?: { home: string | null } }) : {});
  return { directory, agent, options, readRecord };
}

describe("signing an agent out from the web app (IM-CONNECTORS)", () => {
  it("has the agent sign itself out of the login in DMW's own profile folder, the one its turns use", async () => {
    const test = setUp("complete");
    expect(await signOutAgent("fake", test.agent, test.options)).toEqual({ kind: "signed_out" });
    expect(test.readRecord().logout).toEqual({ home: agentProfileDirectory(test.directory, "fake") });
  });

  it("leaves an agent without a sign-out of its own as it is", async () => {
    const test = setUp("no_logout");
    expect(await signOutAgent("fake", test.agent, test.options)).toEqual({ kind: "no_method" });
    expect(test.readRecord().logout).toBeUndefined();
  });

  it("gives up on a sign-out that does not end in time", async () => {
    const test = setUp("logout_hangs");
    const outcome = await signOutAgent("fake", test.agent, { ...test.options, signOutTimeoutMilliseconds: 500 });
    expect(outcome.kind).toBe("failed");
  });
});
