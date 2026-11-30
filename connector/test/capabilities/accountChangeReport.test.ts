import { describe, expect, it } from "vitest";

import { useFakeAgent } from "../support/fixtures.js";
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

  // Spec: the orchestrator, 30 Nov (Sol rounds 4 and 5): a failure ends only on a login a session showed, from a
  // request sent after the failure; `initialize` alone shows none, and an earlier request's late answer never
  // replaces a later one's.
  it("knows a login only from a session, dated by when its request was sent", async () => {
    const { reporter } = reporterFor("", listed, {});
    useFakeAgent("auth_required");
    await reporter.discoverAgents();
    // `initialize` succeeded, so the report says ready, yet no session showed a login.
    expect(reporter.agentStatus("fake").status).toBe("ready");
    expect(reporter.authentication.of("fake")).toBeNull();
    const mark = reporter.observationMark();
    await reporter.recheckAgent("fake");
    expect(reporter.authentication.of("fake")).toMatchObject({ signedIn: false });
    expect(reporter.authentication.of("fake")?.startedAt).toBeGreaterThan(mark);

    useFakeAgent("normal");
    await reporter.recheckAgent("fake");
    const signedIn = reporter.authentication.of("fake");
    expect(signedIn?.signedIn).toBe(true);
    // A login request answering an earlier request, arriving late, changes nothing.
    reporter.observeStatus("fake", "not_logged_in", "The agent asks for a login.", mark);
    expect(reporter.authentication.of("fake")).toEqual(signedIn);
  });
});
