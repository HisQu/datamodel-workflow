import { describe, expect, it } from "vitest";

import type { AgentPageEntry } from "../../src/approvalPage/agentControl.js";
import { parseTrayRequest } from "../../src/cli/trayChannel.js";
import { pairingProblemSummary, runningStatus, type RunningFacts } from "../../src/runtime/runtimeStatus.js";

function agent(state: AgentPageEntry["state"], programMissing: AgentPageEntry["program_missing"] = null, compatibility: AgentPageEntry["compatibility"] = "compatible"): AgentPageEntry {
  return {
    agent_id: "claude-code", title: "Claude Code", state, detail: null, signing_in: false, hint: null, version: "2.1.311", program_missing: programMissing, install_url: null,
    compatibility, compatibility_detail: compatibility === "incompatible" ? "It speaks ACP version 2; this connector speaks version 1." : null,
    program_path: "C:/Users/someone/.local/bin/claude.exe", ownership: "user", adapter: "@agentclientprotocol/claude-agent-acp 0.93.0", program: null, permission: null,
  };
}

function facts(overrides: Partial<RunningFacts>): RunningFacts {
  return {
    server: "https://dmw.example.invalid",
    connectorId: "connector-1",
    hub: "ready",
    turnsRunning: 0,
    approvalsWaiting: 0,
    toolRunsOff: false,
    agents: [agent("ready")],
    logFolder: "logs",
    ...overrides,
  };
}

describe("the connector's status for the tray (F50, CI-4.4)", () => {
  // Spec: papercuts 1: a refused pairing presents one recovery action, in German or English.
  it("asks to pair again after refusal or revocation, never after a network problem", () => {
    expect(pairingProblemSummary("authentication_refused")).toMatchObject({ level: "needs_you", action: "pair_again", detail: null });
    expect(["The server no longer knows this PC", "Der Server kennt diesen PC nicht mehr"]).toContain(pairingProblemSummary("authentication_refused")?.label);
    expect(pairingProblemSummary("revoked")).toMatchObject({ action: "pair_again" });
    // A network stop has no pairing end; the parameter type admits only the two ending reasons.
    expect(pairingProblemSummary(null)).toBeNull();
  });
  it("is ready when connected with an agent ready, and says when it works", () => {
    expect(runningStatus(facts({})).summary).toEqual({ level: "ready", label: "Connected to dmw.example.invalid", detail: null });
    expect(runningStatus(facts({ turnsRunning: 2 })).summary).toMatchObject({ level: "ready", label: "Working on 2 turns" });
  });

  // Spec: design note §9 and A-22: a server that welcomes no tool_runs/2 is older than this
  // connector; its own refusal names the wrong remedy, so the connector names the right one and
  // agent turns go on.
  it("says tool runs are off, and that the server needs an update, while connected to an older server", () => {
    const off = "Tool runs are off: dmw.example.invalid is older than this connector and needs an update.";
    expect(runningStatus(facts({ toolRunsOff: true })).summary).toEqual({ level: "ready", label: "Connected to dmw.example.invalid", detail: off });
    expect(runningStatus(facts({ toolRunsOff: true, turnsRunning: 1 })).summary).toMatchObject({ level: "ready", label: "Working on a turn", detail: off });
  });

  it("needs the person when no agent is ready, with the program's own line; a waiting tool approval is the web app's, not this PC's", () => {
    // Johannes, 3 Nov 18:47: approval is answered in the app, never prompted on the PC.
    expect(runningStatus(facts({ approvalsWaiting: 1 })).summary.level).toBe("ready");
    const missing = runningStatus(facts({ agents: [agent("not_installed", { kind: "no_bundled", program: "Claude Code" })] }));
    expect(missing.summary).toEqual({ level: "needs_you", label: "No agent is ready on this PC", detail: "DMW has no bundled Claude Code for this system. Use your own install." });
    const incompatible = runningStatus(facts({ agents: [agent("ready", null, "incompatible")] }));
    expect(incompatible.summary).toMatchObject({ level: "needs_you", detail: "It speaks ACP version 2; this connector speaks version 1." });
    // Unknown is not incompatible: a route that could not be checked still counts as ready.
    expect(runningStatus(facts({ agents: [agent("ready", null, "unknown")] })).summary.level).toBe("ready");
  });

  it("is starting while it connects and an error while the server can't be reached; agents turned off are left out", () => {
    expect(runningStatus(facts({ hub: "authenticating" })).summary.level).toBe("starting");
    expect(runningStatus(facts({ hub: "backing_off" })).summary).toMatchObject({ level: "error", label: "Can't reach dmw.example.invalid" });
    const listed = runningStatus(facts({ agents: [agent("ready"), { ...agent("off"), agent_id: "codex" }] })).agents;
    expect(listed.map((entry) => entry.agent_id)).toEqual(["claude-code"]);
  });

  it("takes only the tray's known requests", () => {
    expect(parseTrayRequest(`{"request":"open_page","section":"agents"}`)).toEqual({ request: "open_page", section: "agents" });
    expect(parseTrayRequest(`{"request":"open_page","section":"elsewhere"}`)).toBeNull();
    expect(parseTrayRequest(`{"request":"stop"}`)).toEqual({ request: "stop" });
    expect(parseTrayRequest(`{"request":"stop_when_idle"}`)).toEqual({ request: "stop_when_idle" });
    expect(parseTrayRequest("not json")).toBeNull();
  });
});
