import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import type { AgentProgramCheck } from "../../src/agentPrograms/agentPrograms.js";
import { CapabilityReporter } from "../../src/capabilities/capabilityReporter.js";
import { agentProgramOf, claudeAdapter } from "../../src/config/agentCatalogue.js";
import { reportedProgram } from "../../src/routes/acp/agentIdentity.js";
import { buildConnectorMessage } from "../../src/protocol/envelope.js";
import { checkOutbound, reportFactLimit } from "../../src/protocol/validation.js";
import { FactStore, maximumObservationsPerRoute } from "../../src/capabilities/facts/factStore.js";
import { JsonRpcError } from "../../src/gta/jsonRpcConnection.js";
import { LocalFirstApiKeyResolver } from "../../src/secrets/apiKeyResolver.js";
import { fakeModelCatalogueScript, temporaryDirectory, testConfiguration, useFakeAgent } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { fakeGta, listed, reporterFor } from "../support/reporterFixtures.js";

/** GTA's discovery and route status, as the sidecar would answer them. */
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
    // Every fact names its provenance: a server reads an unmarked observed window as an estimate (R3-1).
    expect((report.facts ?? []).filter((fact) => fact.provenance !== "stated").map((fact) => fact.key)).toEqual([]);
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

  // Spec: D-4 of the connector-setup draft (15 Nov 09:41), identity scope provisional, awaiting Johannes: the
  // agent's name and version and an observed LLM ID leave the PC only shape-checked; raw values stay local.
  it("reports the agent's identity and observed LLM IDs only shape-checked, keeping the agent listed", async () => {
    const { reporter } = reporterFor("", listed, {});
    useFakeAgent("unchecked_identity");
    await reporter.discoverAgents();
    reporter.observeContextWindow("fake", "Bearer dmwm_fictionaltoken0123456789", { tokens: 100_000, authoritative: true });
    const report = reporter.buildReport("0192f0d0-0000-7000-8000-000000000009");
    const agent = report.agents.find((reported) => reported.agent_id === "fake");
    expect(agent).toMatchObject({ status: "ready", agent_info: { name: "fake", title: "Fake agent", version: null } });
    expect(JSON.stringify(report.facts)).not.toContain("Bearer");
    expect(reporter.facts().some((fact) => fact.subject.model_id === "Bearer dmwm_fictionaltoken0123456789")).toBe(true);
    expect(checkOutbound(buildConnectorMessage("capabilities.changed", { report }, null, "0192f0d0-0000-7000-8000-000000000009"))).toEqual([]);
  });

  // ADR-0046 D-5, S-10 (#203): the app shows which program an agent runs and the tested one, from the report.
  it("reports an agent's program as a choice and release versions only, and a configured command as none", async () => {
    const program = agentProgramOf({ adapter: claudeAdapter });
    if (program === null) throw new Error("The Claude adapter names a program.");
    const own: AgentProgramCheck = { kind: "found", program, choice: "own", bundled: { version: "2.1.300", present: false, downloadable: true }, installed: null, path: "/fictional/claude", identity: null, ownership: "user", version: "2.1.311" };
    expect(reportedProgram(own)).toEqual({ choice: "own", version: "2.1.311", tested_version: "2.1.300", tested_present: false });
    expect(reportedProgram({ ...own, version: "C:\\Users\\Fictional\\claude.exe" })).toMatchObject({ version: null });
    expect(reportedProgram({ kind: "missing", program, choice: "bundled", bundled: null, installed: null })).toEqual({ choice: "bundled", version: null, tested_version: null, tested_present: false });
    expect(reportedProgram(null)).toBeNull();

    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    const report = reporter.buildReport("0192f0d0-0000-7000-8000-00000000000a");
    expect(report.agents.find((reported) => reported.agent_id === "fake")?.program).toBeNull();
    const withProgram = { ...report, agents: report.agents.map((agent) => ({ ...agent, program: reportedProgram(own) })) };
    expect(checkOutbound(buildConnectorMessage("capabilities.changed", { report: withProgram }, null, "0192f0d0-0000-7000-8000-00000000000a"))).toEqual([]);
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
    reporter.observeSession("fake", [{ id: "model", name: "Model", category: "model", type: "select", currentValue: "fake-model-b", options: [{ value: "fake-model-a", name: "Fake model A" }, { value: "fake-model-b", name: "Fake model B" }] }]);
    reporter.observeSession("fake", []);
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
    ]);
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

describe("context windows of agents (D17: discovered, never a constant)", () => {
  const fakeCatalogue = fakeModelCatalogueScript.replaceAll("\\", "/");
  const catalogueToml = `model_catalogue = { command = ["${process.execPath.replaceAll("\\", "/")}", "${fakeCatalogue}"], format = "codex_models" }`;

  // Spec: F106 section 7 offers catalogue models before a session lists them; the session list wins thereafter, including after refresh.
  it("offers the catalogue before the probe, still probes for defaults, and keeps a session's list over the catalogue", async () => {
    const { reporter } = reporterFor("", listed, {}, catalogueToml);
    await reporter.discoverAgents();
    const first = reporter.buildReport("0192f0d0-0000-7000-8000-000000000008").agents[0];
    expect(first?.models).toEqual([{ model_id: "fake-model-a", display_name: "Fake model A" }, { model_id: "fake-model-b", display_name: "Fake model B" }]);
    expect(first?.models_observed_at).toBe(first?.model_catalogue?.read_at);
    expect(first?.default_model_id).toBeNull();
    await reporter.observeUnknownModels();
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000008").agents[0]?.default_model_id).toBe("fake-model-a");
    reporter.observeSession("fake", [{ id: "model", name: "Model", category: "model", type: "select", currentValue: "session-only", options: [{ value: "session-only", name: "Session only" }] }]);
    await reporter.discoverAgents();
    expect(reporter.buildReport("0192f0d0-0000-7000-8000-000000000008").agents[0]?.models).toEqual([{ model_id: "session-only", display_name: "Session only" }]);
  });

  it("come from the agent's own catalogue at discovery, reported with the time it was read", async () => {
    const { reporter } = reporterFor("", listed, {}, catalogueToml);
    await reporter.discoverAgents();
    const facts = (reporter.buildReport("0192f0d0-0000-7000-8000-000000000008").facts ?? []).filter((fact) => fact.key === "context_tokens");
    expect(facts.map((fact) => `${fact.subject.route_id}/${fact.subject.model_id ?? "*"}=${String(fact.value)} ${fact.source}`)).toEqual(
      expect.arrayContaining(["fake/fake-model-a=120000 reported", "fake/fake-model-b=64000 reported"]),
    );
    expect(facts.every((fact) => fact.evidence.endsWith("context_window") && !fact.evidence.includes("/"))).toBe(true);
  });

  it("are validated before the allowance is counted, and what was left out is counted, never shown (R2-4)", async () => {
    const tail = reporterFor("", listed, {}, catalogueToml.replace('"]', '", "invalid_prefix"]'));
    await tail.reporter.discoverAgents();
    const report = tail.reporter.buildReport("0192f0d0-0000-7000-8000-00000000000b");
    expect((report.facts ?? []).filter((fact) => fact.key === "context_tokens").map((fact) => fact.subject.model_id)).toEqual(["fake-model-tail"]);
    expect(report.agents[0]?.model_catalogue).toMatchObject({ state: "read", facts_reported: 1, facts_invalid: 10_001, facts_over_budget: 0 });

    const none = reporterFor("", listed, {}, catalogueToml.replace('"]', '", "all_invalid"]'));
    await none.reporter.discoverAgents();
    const empty = none.reporter.buildReport("0192f0d0-0000-7000-8000-00000000000c");
    expect(empty.agents[0]?.model_catalogue).toMatchObject({ state: "read", facts_reported: 0, facts_invalid: 3, facts_over_budget: 0 });
    expect(typeof empty.agents[0]?.model_catalogue?.read_at).toBe("string");
    expect(JSON.stringify(empty)).not.toContain("m".repeat(201));
  });

  it("share one budget: several large catalogues leave the host's overrides in (R2-5)", async () => {
    const large = (prefix: string) =>
      `model_catalogue = { command = ["${process.execPath.replaceAll("\\", "/")}", "${fakeCatalogue}", "large:15000:${prefix}"], format = "codex_models" }`;
    const second = `
[agents.second]
command = ${JSON.stringify(testConfiguration().agents["fake"]?.command)}
profile = "user"
${large("second")}

[[agents.second.capability_overrides]]
model = "*"
key = "tools"
value = false
note = "fictional owner override"
`;
    const { reporter } = reporterFor(second, listed, { "fictional-key": "fictional-key-value-not-real" }, large("first"));
    await reporter.discover();
    const report = reporter.buildReport("0192f0d0-0000-7000-8000-00000000000d");
    const facts = report.facts ?? [];
    expect(facts.length).toBe(reportFactLimit);
    expect(facts.some((fact) => fact.source === "override_host" && fact.subject.route_id === "second" && fact.key === "tools" && fact.value === false)).toBe(true);
    expect(facts.some((fact) => fact.subject.route_kind === "api_key")).toBe(true);
    const budgets = report.agents.map((agent) => agent.model_catalogue);
    for (const budget of budgets) expect(budget?.facts_over_budget).toBeGreaterThan(0);
    const reported = budgets.reduce((sum, budget) => sum + (budget?.facts_reported ?? 0), 0);
    expect(Math.abs((budgets[0]?.facts_reported ?? 0) - (budgets[1]?.facts_reported ?? 0))).toBeLessThanOrEqual(1);
    expect(reported + facts.filter((fact) => !fact.evidence.startsWith("codex_models catalogue")).length).toBe(reportFactLimit);
    expect(checkOutbound(buildConnectorMessage("capabilities.changed", { report }, null, "0192f0d0-0000-7000-8000-00000000000d"))).toEqual([]);
  });

  it("fail a route whose own facts exceed the report, as a configuration problem (R3-4, R3-5)", async () => {
    const overrideToml = (keys: readonly string[]) =>
      keys.map((key) => ["[[agents.fake.capability_overrides]]", 'model = "fictional-*"', `key = "${key}"`, "value = false", ""].join(String.fromCharCode(10))).join(String.fromCharCode(10));
    const offering = (count: number) => [{
      id: "model",
      name: "Model",
      category: "model" as const,
      type: "select" as const,
      currentValue: "fictional-0",
      options: Array.from({ length: count }, (_, index) => ({ value: `fictional-${String(index)}`, name: `Fictional ${String(index)}` })),
    }];
    // The reviewer's cases: 4 negatives over 5,001 models, and 11 globs over 15,000.
    for (const [keys, models] of [[["tools", "text", "reasoning", "image_input"], 5001], [Array.from({ length: 11 }, (_, index) => `fictional_key_${String(index)}`), 15_000]] as const) {
      const { reporter } = reporterFor(overrideToml(keys), listed, {});
      await reporter.discoverAgents();
      reporter.observeSession("fake", offering(models));
      const report = reporter.buildReport("0192f0d0-0000-7000-8000-00000000000e");
      expect((report.facts ?? []).length).toBeLessThanOrEqual(reportFactLimit);
      expect(report.agents[0]).toMatchObject({ status: "failed", problem: { code: "configuration_invalid" } });
      // The entries that did not fit are named, with key, pattern and counts, and the shared limit (R4-3).
      const detail = report.agents[0]?.problem?.detail ?? "";
      expect(detail).toContain(`limit of ${String(reportFactLimit)} facts, shared by every route of this PC`);
      if (models === 5001) expect(detail).toContain('entry 4 (key image_input, model "fictional-*"): 5001 facts, 4 left out');
      else expect(detail).toMatch(/entry 2 \(key fictional_key_1, model "fictional-\*"\): 15000 facts, \d+ left out; .*and 5 more entries\./);
      expect(checkOutbound(buildConnectorMessage("capabilities.changed", { report }, null, "0192f0d0-0000-7000-8000-00000000000e"))).toEqual([]);
    }
  });

  it("count rows the parser refused, and report malformed output as a failed read (R3-6)", async () => {
    const unusable = reporterFor("", listed, {}, catalogueToml.replace('"]', '", "unusable"]'));
    await unusable.reporter.discoverAgents();
    expect(unusable.reporter.buildReport("0192f0d0-0000-7000-8000-00000000000f").agents[0]?.model_catalogue).toMatchObject({ state: "read", facts_reported: 0, facts_invalid: 3 });

    const malformed = reporterFor("", listed, {}, catalogueToml.replace('"]', '", "not_json"]'));
    await malformed.reporter.discoverAgents();
    expect(malformed.reporter.buildReport("0192f0d0-0000-7000-8000-000000000010").agents[0]?.model_catalogue).toMatchObject({ state: "failed", facts_reported: 0 });
  });

  it("count optional facts left out at the limit without blocking any route, and bound stored observations (R4-2)", async () => {
    const command = JSON.stringify(testConfiguration().agents["fake"]?.command);
    const quiet = (agentId: string) => `
[agents.${agentId}]
command = ${command}
profile = "user"
`;
    const overrides = `
[[agents.fake.capability_overrides]]
model = "fictional-*"
key = "tools"
value = false
`;
    const { reporter, factStore, dataDirectory } = reporterFor(quiet("alpha") + quiet("beta"), listed, {}, overrides);
    // The reviewer's case: alpha has no overrides but many stored estimates.
    factStore.observed("agent", "alpha", Array.from({ length: 20_001 }, (_, index) => ({ modelId: `fictional-${String(index)}`, key: "context_tokens", value: 64_000, evidence: "acp usage_update: size at the end of a completed turn", provenance: "estimate" as const })));
    const stored = JSON.parse(fs.readFileSync(path.join(dataDirectory, "capability-facts.json"), "utf8")) as { facts: unknown[] };
    expect(stored.facts).toHaveLength(maximumObservationsPerRoute);

    await reporter.discoverAgents();
    // The owner's overrides on another agent take almost all of the shared room, and all fit.
    reporter.observeSession("fake", [{ id: "model", name: "Model", category: "model", type: "select", currentValue: "fictional-0", options: Array.from({ length: reportFactLimit - 10 }, (_, index) => ({ value: `fictional-${String(index)}`, name: `Fictional ${String(index)}` })) }]);
    const report = reporter.buildReport("0192f0d0-0000-7000-8000-000000000011");
    expect((report.facts ?? []).length).toBe(reportFactLimit);
    const byId = Object.fromEntries(report.agents.map((agent) => [agent.agent_id, agent]));
    for (const agentId of ["fake", "alpha", "beta"]) expect(byId[agentId]).toMatchObject({ status: "ready", problem: null });
    expect(byId["alpha"]?.omitted_facts).toBeGreaterThanOrEqual(maximumObservationsPerRoute - 10);
    expect(byId["beta"]?.omitted_facts).toBeGreaterThan(0);
    expect(byId["fake"]?.omitted_facts).toBeGreaterThan(0);
    expect(checkOutbound(buildConnectorMessage("capabilities.changed", { report }, null, "0192f0d0-0000-7000-8000-000000000011"))).toEqual([]);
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

  it("are stored as the last size a turn reported, an estimate the server does not decide with (R2-1)", async () => {
    const first = reporterFor("", listed, {});
    await first.reporter.discoverAgents();
    let changes = 0;
    first.reporter.onChange(() => { changes += 1; });
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 200_000, authoritative: false });
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 200_000, authoritative: false });
    expect(changes).toBe(1);
    const window = () => first.reporter.facts().find((fact) => fact.key === "context_tokens" && fact.source === "observed");
    // A smaller later size replaces it: an estimate is no lower bound.
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 120_000, authoritative: false });
    expect(window()).toMatchObject({ value: 120_000, provenance: "estimate", evidence: "acp usage_update: size at the end of a completed turn" });
    first.reporter.observeContextWindow("fake", "fake-model-a", { tokens: 128_000, authoritative: true });
    expect(window()).toMatchObject({ value: 128_000, provenance: "stated" });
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
    expect(observed.map((fact) => [fact.subject.model_id, fact.value, fact.provenance])).toEqual([["fake-model-a", 128_000, "stated"]]);
  });

  it("keep a file in a format they do not know, and write nothing to it (R3-8)", () => {
    const dataDirectory = temporaryDirectory("reporter");
    const file = path.join(dataDirectory, "capability-facts.json");
    const future = JSON.stringify({ format: "dmw-connector-capability-facts/99", facts: [{ fictional: "a newer shape" }], future_state: "fictional" });
    fs.writeFileSync(file, future);
    const store = new FactStore(dataDirectory);
    expect(store.facts()).toEqual([]);
    store.probed("agent", "fake", [{ modelId: "fake-model-a", key: "tools", value: true, evidence: "fictional probe" }]);
    expect(store.observed("agent", "fake", [{ modelId: "fake-model-a", key: "context_tokens", value: 1000, evidence: "fictional", provenance: "estimate" }])).toBe(false);
    expect(fs.readFileSync(file, "utf8")).toBe(future);
    expect(store.unsupportedFormat()).toBe("dmw-connector-capability-facts/99");
    // A format outside the family is not named in a log.
    fs.writeFileSync(file, JSON.stringify({ format: "C:/Users/someone/secret", facts: [] }));
    expect(new FactStore(dataDirectory).unsupportedFormat()).toBe("an unknown format");
  });

  it("drop the earlier format's route-wide windows on load and keep probes and models' own as estimates (R2-2)", () => {
    const dataDirectory = temporaryDirectory("reporter");
    const fact = (modelId: string | null, key: string, value: number | boolean, source: string) => ({
      subject: { route_kind: "agent", route_id: "fake", model_id: modelId },
      key,
      value,
      source,
      observed_at: "2026-10-26T09:00:00.000Z",
      evidence: "acp usage_update: size, after a completed turn",
    });
    fs.writeFileSync(
      path.join(dataDirectory, "capability-facts.json"),
      JSON.stringify({
        format: "dmw-connector-capability-facts/1",
        facts: [
          fact(null, "context_tokens", 200_000, "observed"),
          fact("fake-model-a", "context_tokens", 200_000, "observed"),
          fact(null, "reasoning", true, "probed"),
        ],
      }),
    );
    const loaded = new FactStore(dataDirectory).facts().map((stored) => [stored.subject.model_id, stored.key, stored.source, stored.provenance ?? "stated"]);
    expect(loaded).toEqual([
      ["fake-model-a", "context_tokens", "observed", "estimate"],
      [null, "reasoning", "probed", "stated"],
    ]);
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
