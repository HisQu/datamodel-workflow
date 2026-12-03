import { describe, expect, it } from "vitest";

import path from "node:path";

import { AgentAccounts, type AccountOperationEnd } from "../../src/agentAccounts/agentAccounts.js";
import { temporaryDirectory, testConfiguration, useFakeAgent } from "../support/fixtures.js";

/** The fake agent's account state, as the running connector keeps it. */
const accountsIn = (file: string | null) => new AgentAccounts(testConfiguration().agents, file);

async function endedAs(accounts: AgentAccounts, operation: "sign_in" | "sign_out", end: AccountOperationEnd): Promise<void> {
  const start = accounts.start("fake", { operation, run: () => Promise.resolve(end) });
  if (start.kind === "started") await start.ended;
}
import { listed, reporterFor } from "../support/reporterFixtures.js";

// Spec: the orchestrator, 30 Nov (Sol r1 S3): a failed sign-in or sign-out reaches the server with its cause, so the
// card says why; never the agent's own text.
describe("an agent's failed sign-in or sign-out in the report (IM-CONNECTORS)", () => {
  it("carries why it failed while that is the agent's account state, and nothing once the next one starts", async () => {
    const accounts = accountsIn(null);
    const { reporter } = reporterFor("", listed, {}, "", accounts);
    const fake = () => reporter.buildReport("0192f0d0-0000-7000-8000-0000000000c1").agents.find((agent) => agent.agent_id === "fake");
    await endedAs(accounts, "sign_out", "sign_out_failed");
    expect(fake()?.account_change_failed).toBe("sign_out_failed");
    accounts.start("fake", { operation: "sign_in", run: (signal) => new Promise((resolve) => { signal.addEventListener("abort", () => { resolve("cancelled"); }); }) });
    expect(fake()?.account_change_failed).toBeNull();
    await accounts.close();
  });

  // Spec: connector.md, agent account state (orchestrator, 30 Nov; Sol round 5): `initialize` alone shows no login, so a
  // failed sign-in kept across a restart stays until the agent's own probe session shows it signed in.
  it("keeps a restored failed sign-in through initialize, until a probe session opens signed in", async () => {
    const file = path.join(temporaryDirectory("account-restart"), "account-changes.json");
    await endedAs(accountsIn(file), "sign_in", "sign_in_timed_out");

    const accounts = accountsIn(file);
    const { reporter } = reporterFor("", listed, {}, "", accounts);
    useFakeAgent("auth_required");
    await reporter.discoverAgents();
    expect(reporter.agentStatus("fake").status).toBe("not_logged_in");
    expect(accounts.failure("fake")).toBe("sign_in_timed_out");
    // The probe session is refused for a login: what the failure already says.
    await reporter.recheckAgent("fake");
    expect(accounts.failure("fake")).toBe("sign_in_timed_out");

    // An initialize refused for a login proves nothing either (Sol round 6).
    useFakeAgent("initialize_auth_required");
    await reporter.recheckAgent("fake");
    expect(accounts.failure("fake")).toBe("sign_in_timed_out");

    useFakeAgent("auth_status_signed_in");
    await reporter.recheckAgent("fake");
    expect(accounts.state("fake")).toEqual({ kind: "signed_in" });
    expect(reporter.agentStatus("fake").status).toBe("ready");
    expect(accountsIn(file).failure("fake")).toBeNull();
  });

  // Spec: the same: with no sign-in of DMW's own, `initialize` leaves the login unknown, and a probe session decides it.
  it("leaves the login unknown after initialize alone, and takes it from the probe session", async () => {
    const accounts = accountsIn(null);
    const { reporter } = reporterFor("", listed, {}, "", accounts);
    useFakeAgent("auth_required");
    await reporter.discoverAgents();
    expect(accounts.state("fake")).toEqual({ kind: "unknown" });
    await reporter.recheckAgent("fake");
    expect(accounts.state("fake")).toEqual({ kind: "needs_sign_in" });
    expect(reporter.agentStatus("fake").status).toBe("not_logged_in");
  });
});
