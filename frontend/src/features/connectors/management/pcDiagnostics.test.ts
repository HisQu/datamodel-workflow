import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import type { ConnectorStatus } from "../../../api/connectorStatus";
import { pcDiagnosticsText } from "./pcDiagnostics";

const reported: ConnectorStatus = {
  online: true, lastSeenAt: "2026-11-19T08:00:00.000Z", reportReceivedAt: "2026-11-19T08:00:00.000Z", runningVersion: "0.1.12",
  agents: [{
    agentId: "codex", status: "failed", unavailableBecause: "failed", title: "Codex", models: [], modelsObservedAt: null,
    defaultModelId: null, reasoningEfforts: [], catalogue: { state: "failed", reported: 0, invalid: 0, overBudget: 0, cause: "timed_out" },
    problem: "spawn C:\\Users\\Fictional Person\\codex.exe failed: token sk-fictional", omittedFacts: 0,
    program: { choice: "own", version: "0.167.2", testedVersion: "0.160.1", testedPresent: false },
  }],
  apiRoutes: [{
    routeId: "openai-main", status: "ready", baseUrlHost: "llm.fictional-institute.example", keyPresent: true, models: [], api: "openai",
    providerState: "rate_limited", unavailableBecause: "blocked", problem: "quota of Fictional Person", omittedFacts: 2,
  }],
  permissionProfiles: [], factSources: {}, gta: { version: "0.4.1", revision: "abc1234" }, approvalPageUrl: "http://127.0.0.1:4711/", agentsAtOnce: 2,
};

function pc(status: ConnectorStatus): ListedConnector {
  return {
    connectorId: "fictional-pc", userId: "fictional-owner", state: "active", name: "Fictional laptop", givenName: "Fictional laptop",
    toolApproval: "automatic", pairedAt: "2026-10-21T08:00:00.000Z", revokedAt: null, hostedByServer: false,
    device: { label: "FICTIONAL-DEVICE", platformOs: "win32", platformArch: "x64", connectorVersion: "0.1.10", keyFingerprint: "00:11:22" },
    status,
  };
}

// Spec: ADR-0046 D-4, #207 ("Diagnose kopieren" auf der Seite des PCs: Versionen, Programme, … bereinigt,
// zum Einfügen in ein Issue): structured facts and reason codes only, never a name, path, address or free text.
describe("the diagnostics a PC's line copies for an issue", () => {
  it("names versions, the system, each agent's program and every reason code", () => {
    const text = pcDiagnosticsText(pc(reported));
    for (const fact of ["0.1.12", "win32", "x64", "GTA 0.4.1", "codex", "failed", "own 0.167.2", "tested 0.160.1", "timed_out", "openai-main", "rate_limited", "blocked", "key present", "2 facts left out"]) {
      expect(text).toContain(fact);
    }
  });

  it("leaves out the PC's and the computer's names, the key, addresses and what the connector wrote in words", () => {
    const text = pcDiagnosticsText(pc(reported));
    for (const personal of ["Fictional", "FICTIONAL-DEVICE", "00:11:22", "fictional-institute", "127.0.0.1", "C:\\", "sk-", "quota"]) {
      expect(text).not.toContain(personal);
    }
  });

  it("says when the PC has not reported, and leaves the program out where an older connector sent none", () => {
    const silent = pcDiagnosticsText(pc({ ...reported, reportReceivedAt: null, runningVersion: null, agents: [], apiRoutes: [], gta: null }));
    expect(silent).toContain("0.1.10");
    expect(silent).toContain("no report");
    const older = pcDiagnosticsText(pc({ ...reported, agents: reported.agents.map((agent) => ({ ...agent, program: null })) }));
    expect(older).not.toContain("program");
  });
});
