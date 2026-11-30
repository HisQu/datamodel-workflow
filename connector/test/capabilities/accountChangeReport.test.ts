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

  // Spec: the orchestrator, 30 Nov (Sol round 4): a failure ends only on a status a check found after it was
  // recorded, so the reporter dates each status by when its check started.
  it("dates each status by when the check that found it started", async () => {
    const { reporter } = reporterFor("", listed, {});
    await reporter.recheckAgent("fake");
    const mark = reporter.observationMark();
    expect(reporter.agentStatusObservedFrom("fake")).toBeLessThanOrEqual(mark);
    const checking = reporter.recheckAgent("fake");
    // Started after the mark, but not yet found: the status is still the earlier one.
    expect(reporter.agentStatusObservedFrom("fake")).toBeLessThanOrEqual(mark);
    await checking;
    expect(reporter.agentStatus("fake").status).toBe("ready");
    expect(reporter.agentStatusObservedFrom("fake")).toBeGreaterThan(mark);
    const later = reporter.observationMark();
    reporter.observeStatus("fake", "not_logged_in", "The agent asks for a login.");
    expect(reporter.agentStatusObservedFrom("fake")).toBeGreaterThan(later);
  });
});
