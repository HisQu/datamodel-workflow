import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import type { ApiCapabilitySource } from "../../src/capabilities/apiRouteReports.js";
import { CapabilityReporter } from "../../src/capabilities/capabilityReporter.js";
import { buildConnectorMessage } from "../../src/protocol/envelope.js";
import { checkOutbound } from "../../src/protocol/validation.js";
import { FactStore } from "../../src/capabilities/facts/factStore.js";
import type { GtaRouteCapabilities } from "../../src/gta/gtaContract.js";
import { JsonRpcError } from "../../src/gta/jsonRpcConnection.js";
import { LocalFirstApiKeyResolver } from "../../src/secrets/apiKeyResolver.js";
import { fakeModelCatalogueScript, temporaryDirectory, testConfiguration, useFakeAgent } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

/** GTA's discovery and route status, as the sidecar would answer them. */
function fakeGta(discovery: GtaRouteCapabilities | JsonRpcError): ApiCapabilitySource & { identity: null } {
  return {
    discover: () => (discovery instanceof JsonRpcError ? Promise.reject(discovery) : Promise.resolve(discovery)),
    routesStatus: () => Promise.resolve([{ route_id: "local", state: "insufficient_credits", retry_after_seconds: 60, observed_at: "2026-10-20T09:00:00+00:00" }]),
    identity: null,
  };
}

function reporterFor(extraToml: string, discovery: GtaRouteCapabilities | JsonRpcError, keys: Record<string, string>, agentToml = "") {
  useFakeAgent("normal");
  const dataDirectory = temporaryDirectory("reporter");
  const store = new InMemorySecretStore();
  for (const [name, value] of Object.entries(keys)) store.write(name, value);
  const factStore = new FactStore(dataDirectory);
  const reporter = new CapabilityReporter({
    configuration: testConfiguration(extraToml, agentToml),
    connectorVersion: "0.0.0-test",
    probeOptions: { dataDirectory, connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000 },
    apiKeys: new LocalFirstApiKeyResolver(store),
    factStore,
    gta: fakeGta(discovery),
  });
  return { reporter, factStore, dataDirectory };
}

const listed: GtaRouteCapabilities = {
  route: { id: "local", provider: "kisski" },
  listing_digest: "0".repeat(64),
  discovered_at: "2026-10-20T08:00:00+00:00",
  listed_at: "2026-10-20T08:00:00+00:00",
  models: [
    { model: "fake-model", display_name: "Fake model", context_window_tokens: { value: 100_000, source: "reported" }, native_tool_calls: { value: true, source: "probed" } },
    { model: "other-model", display_name: "Other", context_window_tokens: { value: 5_000, source: "reported" } },
  ],
};

describe("the capability report's facts (CAP-1, CAP-2)", () => {
  it("joins what the agent and GTA reported, the host's overrides and stored probes", async () => {
    const { reporter, factStore } = reporterFor(
      `
[[agents.fake.capability_overrides]]
model = "*"
key = "native_skills"
value = true

[[api_routes.local.capability_overrides]]
model = "fake-*"
key = "tools"
value = true
note = "checked by hand"
`,
      listed,
      { "fictional-key": "fictional-key-value-not-real" },
    );
    factStore.probed("agent", "fake", [{ modelId: null, key: "reasoning", value: true, evidence: "probe" }]);
    factStore.probed("agent", "removed-agent", [{ modelId: "x", key: "text", value: true, evidence: "probe" }]);
    await reporter.discover();
    const report = reporter.buildReport("0192f0d0-0000-7000-8000-000000000001");

    const summary = (report.facts ?? []).map((fact) => `${fact.subject.route_id}/${fact.subject.model_id ?? "*"} ${fact.key}=${String(fact.value)} ${fact.source}`);
    expect(summary).toEqual(
      expect.arrayContaining([
        "fake/* image_input=false reported",
        "fake/* embedded_context=true reported",
        "fake/* mcp_http=true reported",
        "fake/* native_skills=true override_host",
        "fake/* reasoning=true probed",
        "local/* tools=true reported",
        "local/fake-model context_tokens=100000 reported",
        "local/fake-model native_tool_calls=true probed",
        "local/fake-model tools=true override_host",
      ]),
    );
    // Configured models narrow what is offered, and the facts with them.
    expect(summary.some((line) => line.includes("other-model"))).toBe(false);
    expect(summary.some((line) => line.startsWith("removed-agent"))).toBe(false);
    expect(report.api_routes[0]).toMatchObject({
      route_id: "local",
      status: "ready",
      api: "openai_compatible",
      base_url_host: "127.0.0.1:9",
      models: [{ model_id: "fake-model", display_name: "Fake model" }],
      provider_status: { state: "insufficient_credits", retry_after_seconds: 60, observed_at: "2026-10-20T09:00:00.000Z" },
    });
    expect(report.agents[0]).toMatchObject({ agent_id: "fake", status: "ready", runtime: "acp" });
  });

  it("reports a missing key without asking the provider, and a refused key as such", async () => {
    const missing = reporterFor("", listed, {});
    await missing.reporter.discover();
    expect(missing.reporter.buildReport("0192f0d0-0000-7000-8000-000000000002").api_routes[0]).toMatchObject({
      status: "failed",
      key_present: false,
      problem: { code: "agent_unavailable" },
    });
    const refused = reporterFor("", new JsonRpcError(-32001, "refused", { gta_code: "authentication" }), { "fictional-key": "fictional-key-value-not-real" });
    await refused.reporter.discover();
    expect(refused.reporter.buildReport("0192f0d0-0000-7000-8000-000000000003").api_routes[0]).toMatchObject({
      status: "failed",
      key_present: true,
      problem: { code: "provider_authentication_failed" },
    });
  });
});

describe("the capability report's permission profiles (CN-8, Q-81)", () => {
  it("says which profiles open their workspace to reviewed tools, so the web app can offer one", () => {
    const { reporter } = reporterFor(
      `
[workspaces.reports]
path = "C:/fictional/workspace"

[permission_profiles.reports-tools]
workspace = "reports"
read = "deny"
write = "deny"
execute = "deny"
fetch = "deny"
item_tools_workspace = "read"
`,
      listed,
      {},
    );
    const profiles = reporter.buildReport("0192f0d0-0000-7000-8000-000000000004").permission_profiles;
    expect(profiles.find((profile) => profile.name === "reports-tools")).toMatchObject({ has_workspace: true, item_tools_workspace: "read" });
    expect(profiles.find((profile) => profile.name === "dmw_tools_only")).toMatchObject({ has_workspace: false, item_tools_workspace: "none" });
  });
});

describe("the agents' models before the first turn (CN-4)", () => {
  it("are observed at start with one session without a prompt, for agents whose models are not known yet", async () => {
    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000005").agents[0]?.models).toEqual([]);

    await reporter.observeUnknownModels();

    const agent = reporter.buildReport("0192f0d0-0000-7000-8000-000000000006").agents[0];
    expect(agent?.models.length).toBeGreaterThan(0);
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

describe("context windows of agents (D17: discovered, never a constant)", () => {
  const fakeCatalogue = fakeModelCatalogueScript.replaceAll("\\", "/");
  const catalogueToml = `model_catalogue = { command = ["${process.execPath.replaceAll("\\", "/")}", "${fakeCatalogue}"], format = "codex_models" }`;

  it("come from the agent's own catalogue at discovery, reported with the time it was read", async () => {
    const { reporter } = reporterFor("", listed, {}, catalogueToml);
    await reporter.discoverAgents();
    const facts = (reporter.buildReport("0192f0d0-0000-7000-8000-000000000008").facts ?? []).filter((fact) => fact.key === "context_tokens");
    expect(facts.map((fact) => `${fact.subject.route_id}/${fact.subject.model_id ?? "*"}=${String(fact.value)} ${fact.source}`)).toEqual(
      expect.arrayContaining(["fake/fake-model-a=120000 reported", "fake/fake-model-b=64000 reported"]),
    );
    expect(facts.every((fact) => fact.evidence.endsWith("context_window") && !fact.evidence.includes("/"))).toBe(true);
  });

  it("drop a catalogue row the protocol would refuse and keep the others", async () => {
    const { reporter } = reporterFor("", listed, {}, catalogueToml.replace('"]', '", "bad_row"]'));
    await reporter.discoverAgents();
    const report = reporter.buildReport("0192f0d0-0000-7000-8000-000000000009");
    const windows = (report.facts ?? []).filter((fact) => fact.key === "context_tokens");
    expect(windows.map((fact) => fact.subject.model_id)).toEqual(["fake-model-a"]);
    expect(checkOutbound(buildConnectorMessage("capabilities.changed", { report }, null, "0192f0d0-0000-7000-8000-000000000009"))).toEqual([]);
  });

  it("name the format and the program in their evidence, never an argument", async () => {
    const withSecret = `model_catalogue = { command = ["${process.execPath.replaceAll("\\", "/")}", "${fakeCatalogue}", "--api-key=sk-fictional0123456789"], format = "codex_models" }`;
    const { reporter } = reporterFor("", listed, {}, withSecret);
    await reporter.discoverAgents();
    const evidence = reporter.facts().filter((fact) => fact.key === "context_tokens").map((fact) => fact.evidence);
    expect(evidence.length).toBeGreaterThan(0);
    expect(new Set(evidence)).toEqual(new Set(["codex_models catalogue of node: context_window"]));
  });

  it("keep the largest a turn observed, unless a smaller one is authoritative, across a restart", async () => {
    const first = reporterFor("", listed, {});
    await first.reporter.discoverAgents();
    let changes = 0;
    first.reporter.onChange(() => { changes += 1; });
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 200_000, authoritative: false });
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 200_000, authoritative: false });
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 120_000, authoritative: false });
    expect(changes).toBe(1);
    const window = () => first.reporter.facts().find((fact) => fact.key === "context_tokens" && fact.source === "observed");
    expect(window()?.value).toBe(200_000);
    expect(window()?.evidence).toContain("at least");
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 128_000, authoritative: true });
    expect(window()?.value).toBe(128_000);
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 300_000, authoritative: false });
    expect(window()?.value).toBe(128_000);

    const restarted = new CapabilityReporter({
      configuration: testConfiguration(),
      connectorVersion: "0.0.0-test",
      probeOptions: { dataDirectory: first.dataDirectory, connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000 },
      apiKeys: new LocalFirstApiKeyResolver(new InMemorySecretStore()),
      factStore: new FactStore(first.dataDirectory),
      gta: fakeGta(listed),
    });
    const observed = restarted.facts().filter((fact) => fact.key === "context_tokens" && fact.source === "observed");
    expect(observed.map((fact) => [fact.subject.model_id, fact.value])).toEqual([["fake-model-a", 128_000]]);
  });

  it("are published from the catalogue though the probe session never opens, which is ended at its deadline", async () => {
    const dataDirectory = temporaryDirectory("reporter");
    const reporter = new CapabilityReporter({
      configuration: testConfiguration("", catalogueToml),
      connectorVersion: "0.0.0-test",
      probeOptions: { dataDirectory, connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 2_000 },
      apiKeys: new LocalFirstApiKeyResolver(new InMemorySecretStore()),
      factStore: new FactStore(dataDirectory),
      gta: fakeGta(listed),
    });
    useFakeAgent("session_new_hangs");
    await reporter.discoverAgents();
    const events: string[] = [];
    reporter.onChange(() => {
      const windows = reporter.facts().filter((fact) => fact.key === "context_tokens" && fact.source === "reported").length;
      events.push(`change with ${String(windows)} catalogue windows`);
    });
    const started = Date.now();
    await reporter.refreshModels("fake").then(() => events.push("refresh done"));
    expect(Date.now() - started).toBeLessThan(10_000);
    // The catalogue is reported while the probe session still hangs, before the refresh ends.
    expect(events[0]).toBe("change with 2 catalogue windows");
    expect(events.indexOf("refresh done")).toBeGreaterThan(0);
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-00000000000a").agents[0]).toMatchObject({ status: "failed" });
  });

  it("are read again when a turn shows the agent was updated", async () => {
    const { reporter } = reporterFor("", listed, {}, catalogueToml);
    await reporter.discoverAgents();
    let changes = 0;
    reporter.onChange(() => { changes += 1; });
    reporter.observeAgentVersion("fake", "0.0.1");
    expect(changes).toBe(0);
    reporter.observeAgentVersion("fake", "0.0.2");
    await vi.waitFor(() => { expect(changes).toBe(1); }, { timeout: 15_000 });
  });
});
