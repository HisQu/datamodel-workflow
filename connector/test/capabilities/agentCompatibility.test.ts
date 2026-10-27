import { PROTOCOL_VERSION } from "@agentclientprotocol/sdk";
import { describe, expect, it } from "vitest";

import { agentCompatibility } from "../../src/capabilities/agentCompatibility.js";
import type { AgentProbeResult } from "../../src/capabilities/agentProbe.js";

function initialized(acpProtocolVersion: number): AgentProbeResult {
  return {
    kind: "initialized",
    adapter: { package: "@agentclientprotocol/claude-agent-acp", version: "0.93.0" },
    agentInfo: null,
    acpProtocolVersion,
    promptCapabilities: { image: false, audio: false, embedded_context: false },
    mcpTransports: { http: false, sse: false, stdio: true },
    facts: [],
    probedAt: "2026-10-27T16:00:00.000Z",
  };
}

describe("an agent's compatibility, discovered at run time (provider-updates report §4)", () => {
  it("is compatible when it negotiates the connector's ACP version, incompatible when it negotiates another", () => {
    expect(agentCompatibility(initialized(PROTOCOL_VERSION))).toEqual({ state: "compatible" });
    expect(agentCompatibility(initialized(PROTOCOL_VERSION + 1))).toMatchObject({ state: "incompatible" });
  });

  it("is unknown when nothing established it, and not reported for an agent that is not installed", () => {
    expect(agentCompatibility(null)).toMatchObject({ state: "unknown" });
    expect(agentCompatibility({ kind: "failed", detail: "the adapter did not complete initialize", adapter: null })).toMatchObject({ state: "unknown" });
    expect(agentCompatibility({ kind: "not_installed", detail: "Claude Code is not installed on this PC", adapter: null })).toBeNull();
  });
});
