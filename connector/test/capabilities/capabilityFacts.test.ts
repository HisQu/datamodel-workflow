import fs from "node:fs";
import path from "node:path";

import type { SessionConfigOption } from "@agentclientprotocol/sdk";
import { describe, expect, it } from "vitest";

import { initializeFacts, sessionConfigFacts } from "../../src/capabilities/facts/acpFacts.js";
import { globMatches } from "../../src/capabilities/facts/capabilityFacts.js";
import { FactStore } from "../../src/capabilities/facts/factStore.js";
import { gtaFacts, gtaRouteFacts } from "../../src/capabilities/facts/gtaFacts.js";
import { hostOverrideExpansions } from "../../src/capabilities/facts/hostOverrides.js";
import { resolveCommand } from "../../src/childProcess/commandResolution.js";
import { temporaryDirectory } from "../support/fixtures.js";

describe("facts an ACP agent reports (CAP-1)", () => {
  it("reads initialize, treating an omitted capability as ACP's unsupported", () => {
    const facts = initializeFacts({
      protocolVersion: 1,
      agentCapabilities: { promptCapabilities: { image: true }, mcpCapabilities: { http: true }, loadSession: false },
    });
    const byKey = Object.fromEntries(facts.map((fact) => [fact.key, fact.value]));
    expect(byKey).toEqual({ text: true, tools: true, image_input: true, audio_input: false, embedded_context: false, mcp_http: true, session_load: false });
    expect(facts.every((fact) => fact.modelId === null && fact.evidence.startsWith("acp"))).toBe(true);
  });

  it("takes a thought_level option as reasoning for the model a new session starts with, also as the agent's default, and its absence as nothing", () => {
    const model: SessionConfigOption = { id: "model", name: "Model", category: "model", type: "select", currentValue: "fictional-agent-model", options: [{ value: "fictional-agent-model", name: "M" }] };
    const effort: SessionConfigOption = { id: "effort", name: "Effort", category: "thought_level", type: "select", currentValue: "high", options: [{ value: "high", name: "High" }] };
    expect(sessionConfigFacts([model, effort])).toEqual([
      // The route with no model runs on what a new session starts with: the same model.
      { modelId: null, key: "reasoning", value: true, evidence: "acp session: a thought_level config option of the model a new session starts with" },
      { modelId: "fictional-agent-model", key: "reasoning", value: true, evidence: "acp session: a thought_level config option" },
    ]);
    expect(sessionConfigFacts([model])).toEqual([]);
  });
});

describe("host overrides in connector.toml", () => {
  it("speak for the whole route with *, else for each known model a glob matches", () => {
    const overrides = [
      { model: "*", key: "native_skills", value: true, note: "" },
      { model: "fictional-open-*", key: "tools", value: true, note: "checked by hand" },
    ];
    // Each entry keeps its place, key and pattern, so a report can name it (R4-3).
    expect(hostOverrideExpansions(overrides, ["fictional-open-70b", "fictional-other"])).toEqual([
      { entry: 1, key: "native_skills", model: "*", facts: [{ modelId: null, key: "native_skills", value: true, evidence: "connector.toml" }] },
      { entry: 2, key: "tools", model: "fictional-open-*", facts: [{ modelId: "fictional-open-70b", key: "tools", value: true, evidence: "connector.toml: checked by hand" }] },
    ]);
    expect(globMatches("a?c*", "abcdef")).toBe(true);
    expect(globMatches("a.c", "abc")).toBe(false);
  });
});

describe("the fact store", () => {
  it("keeps an agent's probed facts across processes, the later one replacing the same claim", () => {
    const directory = temporaryDirectory("facts");
    const store = new FactStore(directory);
    store.probed("agent", "codex", [{ modelId: "fictional-agent-model", key: "reasoning", value: false, evidence: "probe" }]);
    store.probed("agent", "codex", [{ modelId: "fictional-agent-model", key: "reasoning", value: true, evidence: "probe: again" }]);
    const reopened = new FactStore(directory).facts();
    expect(reopened.map((fact) => `${fact.source}:${fact.key}=${String(fact.value)}`)).toEqual(["probed:reasoning=true"]);
    expect(reopened.every((fact) => fact.subject.route_id === "codex" && fact.subject.route_kind === "agent")).toBe(true);
    // starts empty from a damaged file.
    {
      const directory = temporaryDirectory("facts-damaged");
      fs.writeFileSync(path.join(directory, "capability-facts.json"), "{ not json");
      expect(new FactStore(directory).facts()).toEqual([]);
    }
  });
});

describe("GTA's facts about API models (ADR-0020)", () => {
  it("keep GTA's source, become the vocabulary's keys, and leave unknown out", () => {
    const facts = gtaFacts("openai", [{
      model: "fictional-chat-a",
      context_window_tokens: { value: 200_000, source: "reported", learned_at: "2026-10-20T08:00:00.123456+00:00" },
      max_output_tokens: { value: null, source: "unknown" },
      native_tool_calls: { value: false, source: "probed", learned_at: "2026-10-20T09:00:00+00:00" },
      thinking: { value: true, source: "observed" },
    }], "2026-10-20T07:00:00+00:00");
    expect(facts.map((fact) => `${fact.key}=${String(fact.value)} ${fact.source} ${fact.observed_at}`)).toEqual([
      "context_tokens=200000 reported 2026-10-20T08:00:00.123Z",
      "native_tool_calls=false probed 2026-10-20T09:00:00.000Z",
      "reasoning=true observed 2026-10-20T07:00:00.000Z",
    ]);
    expect(facts.every((fact) => fact.subject.route_kind === "api_key" && fact.subject.model_id === "fictional-chat-a")).toBe(true);
    // Tools reach every model: natively where probed, else emulated by GTA.
    expect(gtaRouteFacts).toEqual([expect.objectContaining({ modelId: null, key: "tools", value: true })]);
  });
});

describe("configured agent commands", () => {
  it("are found on PATH, a Windows .cmd script through one quoted cmd.exe line", () => {
    const directory = temporaryDirectory("commands");
    fs.writeFileSync(path.join(directory, "fictional-agent.cmd"), "@echo off\r\n");
    const environment = { Path: directory, PATHEXT: ".exe;.cmd", ComSpec: "C:\\Windows\\System32\\cmd.exe" };
    const found = resolveCommand(["fictional-agent", "--experimental-acp"], environment, "win32");
    expect(found).toEqual({
      kind: "found",
      command: "C:\\Windows\\System32\\cmd.exe",
      args: ["/d", "/s", "/c", `""${path.join(directory, "fictional-agent.cmd")}" "--experimental-acp""`],
      windowsVerbatimArguments: true,
    });
    expect(resolveCommand(["fictional-agent", "100%"], environment, "win32")).toMatchObject({ kind: "not_found" });
    expect(resolveCommand(["not-there"], environment, "win32")).toEqual({ kind: "not_found", reason: "not-there is not on PATH" });
  });
});
