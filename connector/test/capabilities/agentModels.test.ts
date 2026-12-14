import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ApiRouteReports } from "../../src/capabilities/apiRouteReports.js";
import { JsonRpcError } from "../../src/gta/jsonRpcConnection.js";
import { LocalFirstApiKeyResolver } from "../../src/secrets/apiKeyResolver.js";
import { testConfiguration, useFakeAgent } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { fakeGta, listed, reporterFor } from "../support/reporterFixtures.js";

describe("the agents' models before the first turn (CN-4)", () => {
  // Spec: F106 Design C reports the default model and offered efforts from the same probe/session, with no invented values.
  it("reports the fresh probe's default model and grouped reasoning efforts, which later sessions leave as they are", async () => {
    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000005").agents[0]).toMatchObject({ default_model_id: null, reasoning_efforts: [] });
    useFakeAgent("reasoning_efforts");
    await reporter.observeUnknownModels();
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000006").agents[0]).toMatchObject({
      default_model_id: "fake-model-a",
      reasoning_efforts: [{ effort_id: "medium", display_name: "Medium" }, { effort_id: "high", display_name: "High" }],
    });

    // BA16-05: a later session, such as a resumed one on another model, is that session's own;
    // only the fresh probe says which model, and which efforts, a new session starts with.
    reporter.observeSession("fake", [{ id: "model", name: "Model", category: "model", type: "select", currentValue: "fake-model-b", options: [{ value: "fake-model-a", name: "Fake model A" }, { value: "fake-model-b", name: "Fake model B" }] }], "extend");
    reporter.observeSession("fake", [], "extend");
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000006").agents[0]).toMatchObject({
      default_model_id: "fake-model-a",
      reasoning_efforts: [{ effort_id: "medium", display_name: "Medium" }, { effort_id: "high", display_name: "High" }],
    });
  });

  // Spec: BA16-05 with Sol R1 S1: a resumed session's effort support is its own model's, never the default route's.
  it("keep a later session's reasoning claim on that session's model, not on the default route", async () => {
    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    await reporter.observeUnknownModels();
    const reasoning = () => (reporter.buildReport("0192f0d0-0000-7000-8000-000000000009").facts ?? []).filter((fact) => fact.key === "reasoning" && fact.subject.route_id === "fake").map((fact) => fact.subject.model_id);
    expect(reasoning()).toEqual([]);

    reporter.observeSession("fake", [
      { id: "model", name: "Model", category: "model", type: "select", currentValue: "fake-model-b", options: [{ value: "fake-model-a", name: "Fake model A" }, { value: "fake-model-b", name: "Fake model B" }] },
      { id: "effort", name: "Effort", category: "thought_level", type: "select", currentValue: "high", options: [{ value: "high", name: "High" }] },
    ], "extend");
    expect(reasoning()).toEqual(["fake-model-b"]);
  });

  it("are observed at start with one session without a prompt, for agents whose models are not known yet", async () => {
    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000005").agents[0]?.models).toEqual([]);

    await reporter.observeUnknownModels();

    const agent = reporter.buildReport("0192f0d0-0000-7000-8000-000000000006").agents[0];
    expect(agent?.models.length).toBeGreaterThan(0);
  });

  // Spec: AGENTS.md discover-provider-facts; Johannes, 25 Nov 14:54: DMW must find newly released LLMs by itself.
  it("are observed again once no session showed them for the check's interval, so a released LLM is offered without a refresh", async () => {
    const hour = 60 * 60_000;
    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    await reporter.observeUnknownModels();
    const offered = () => reporter.buildReport("0192f0d0-0000-7000-8000-000000000010").agents[0]?.models.map((model) => model.model_id);
    expect(offered()).toEqual(["fake-model-a", "fake-model-b"]);
    useFakeAgent("model_released");

    // Seen within the interval: no probe is started.
    await reporter.observeStaleModels(hour);
    expect(offered()).toEqual(["fake-model-a", "fake-model-b"]);

    await reporter.observeStaleModels(hour, Date.now() + hour);
    expect(offered()).toEqual(["fake-model-a", "fake-model-b", "fake-model-c"]);
  });

  // Spec: Sol R1 S1: an unattended check never takes a working agent out of use.
  it("stay as last seen, the agent ready, when such a check's probe session fails", async () => {
    const hour = 60 * 60_000;
    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    await reporter.observeUnknownModels();
    useFakeAgent("session_new_refused");

    await reporter.observeStaleModels(hour, Date.now() + hour);

    expect(reporter.agentStatus("fake").status).toBe("ready");
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000011").agents[0]?.models.map((model) => model.model_id)).toEqual(["fake-model-a", "fake-model-b"]);
  });

  // Spec: TA-5b, CN-4 (M5): such a check opens the agent's default setup, here the person's own login, so its refusal
  // signs out that login only; DMW-only turns meet DMW's own login, which still works (0.1.15 review S2, fixed).
  it("mark only the default login signed out when such a check's session is refused for a login", async () => {
    const hour = 60 * 60_000;
    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    await reporter.observeUnknownModels();
    useFakeAgent("auth_required");

    await reporter.observeStaleModels(hour, Date.now() + hour);

    const agent = reporter.buildReport("0192f0d0-0000-7000-8000-000000000012").agents[0];
    expect(agent).toMatchObject({ status: "not_logged_in", status_by_setup: { extend: "not_logged_in", dmw_only: "ready" } });
    expect(reporter.agentStatus("fake", "dmw_only").status).toBe("ready");
    // Spec: TA-5b (M5, Sol r1 P1): DMW's own login of an agent on the person's profile is neither probed nor signed in here, and
    // `agents login --dmw-only` runs in another process, so a refusal a DMW-only turn saw blocks none of its later turns.
    // leave DMW-only turns to their own turns when the login they use is not the agent's default.
    {
      const { reporter } = reporterFor("", listed, {});
      await reporter.discoverAgents();
      await reporter.observeUnknownModels();

      reporter.beginLoginCheck("fake", "dmw_only").observe({ call: "session/new", outcome: "auth_required" });

      expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000013").agents[0]).toMatchObject({ status: "ready", status_by_setup: { extend: "ready", dmw_only: "ready" } });
    }
  });

  it("count an agent that opens sessions signed out as not logged in, by its own login report (F86)", async () => {
    const statusAfterStart = async (scenario: string) => {
      const { reporter } = reporterFor("", listed, {});
      useFakeAgent(scenario);
      await reporter.discoverAgents();
      await reporter.observeUnknownModels();
      return reporter.buildReport("0192f0d0-0000-7000-8000-000000000008").agents[0]?.status;
    };
    // Claude's adapter opens the session and refuses only the turn; it reports "none" itself.
    expect(await statusAfterStart("auth_status_none")).toBe("not_logged_in");
    expect(await statusAfterStart("auth_status_signed_in")).toBe("ready");
  });

  it("leave the connector running when a probe throws: the agent is reported failed (F-1)", async () => {
    const { reporter, dataDirectory } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    // A file where the probe folders go: making the probe's folder throws.
    const probeFolders = path.join(dataDirectory, "probe-folders");
    fs.rmSync(probeFolders, { recursive: true, force: true });
    fs.writeFileSync(probeFolders, "", "utf8");

    await expect(reporter.observeUnknownModels()).resolves.toBeUndefined();

    const agent = reporter.buildReport("0192f0d0-0000-7000-8000-000000000007").agents[0];
    expect(agent).toMatchObject({ status: "failed", problem: { detail: "the probe session failed unexpectedly" } });
  });
});

// Spec: Sol R2 N1: an unattended check that GTA fails keeps a route as last discovered.
describe("the API routes' LLMs between checks", () => {
  it("stay as last discovered when GTA fails an unattended check, and an attended one reports the failure", async () => {
    let failing = false;
    const gta = { ...fakeGta(listed), discover: () => (failing ? Promise.reject(new JsonRpcError(-32001, "refused", { gta_code: "authentication" })) : Promise.resolve(listed)) };
    const store = new InMemorySecretStore();
    store.write("fictional-key", "fictional-key-value-not-real");
    const routes = new ApiRouteReports({ configuration: testConfiguration(""), apiKeys: new LocalFirstApiKeyResolver(store), gta });
    await routes.discoverAll();
    const before = routes.reports("0192f0d0-0000-7000-8000-000000000012");
    failing = true;

    await routes.discoverAll(false, true);
    expect(routes.reports("0192f0d0-0000-7000-8000-000000000012")).toEqual(before);

    await routes.discoverAll(false);
    expect(routes.reports("0192f0d0-0000-7000-8000-000000000012")[0]?.problem).not.toBeNull();
  });
});
