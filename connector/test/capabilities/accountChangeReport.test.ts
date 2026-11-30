import { describe, expect, it } from "vitest";

import { listed, reporterFor } from "../support/reporterFixtures.js";

// Spec: the orchestrator, 30 Nov (Sol r1 S3): a failed sign-in or sign-out reaches the server with its cause, so the
// card says why; never the agent's own text.
describe("an agent's failed sign-in or sign-out in the report (IM-CONNECTORS)", () => {
  it("carries why it failed, as the runtime keeps it, and nothing once none did", () => {
    const failures = new Map<string, "sign_out_failed">([["fake", "sign_out_failed"]]);
    const { reporter } = reporterFor("", listed, {}, "", (agentId) => failures.get(agentId) ?? null);
    const fake = () => reporter.buildReport("0192f0d0-0000-7000-8000-0000000000c1").agents.find((agent) => agent.agent_id === "fake");
    expect(fake()?.account_change_failed).toBe("sign_out_failed");
    failures.clear();
    expect(fake()?.account_change_failed).toBeNull();
  });
});
