import { describe, expect, it } from "vitest";
import type { ConnectorDownloads } from "../../../api/connectorReleasesApi";
import type { ListedConnector } from "../../../api/connectorsApi";
import { setupProgressOf } from "../setup/setupProgress";
import { connectorPresenceOf, presenceStatusOf } from "./connectorPresence";

const AT = "2026-11-24T08:00:00.000Z";
const READY_AGENT = {
  agentId: "fake",
  status: "ready",
  unavailableBecause: null,
  title: null,
  models: [],
  modelsObservedAt: null,
  defaultModelId: null,
  reasoningEfforts: [],
  catalogue: null,
  problem: null,
  omittedFacts: 0,
  program: null,
  accountChangeFailed: null,
} as const;

function pc(
  id: string,
  options: { platformOs?: string; online?: boolean; runningVersion?: string } = {},
): ListedConnector {
  return {
    connectorId: id,
    userId: "fictional-owner",
    state: "active",
    name: `Fictional ${id}`,
    givenName: null,
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: id,
      platformOs: options.platformOs ?? "linux",
      platformArch: "x64",
      connectorVersion: "0.1.10",
      keyFingerprint: "00:11",
    },
    pairedAt: AT,
    revokedAt: null,
    hostedByServer: false,
    status: {
      online: options.online ?? true,
      lastSeenAt: AT,
      reportReceivedAt: AT,
      runningVersion: options.runningVersion ?? "0.1.10",
      agents: [READY_AGENT],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl: null,
      agentsAtOnce: null,
    },
  };
}

const RELEASE: ConnectorDownloads = {
  version: "0.1.11",
  installScript: "https://dmw.example.invalid/connector/install.sh",
  downloads: [
    {
      os: "linux",
      arch: "x86_64",
      kind: "package",
      file: "dmw-connector-0.1.11-linux",
      size: 1,
      sha256: "ab",
      url: "https://dmw.example.invalid/0.1.11/linux",
    },
  ],
};

const statusOf = (connectors: readonly ListedConnector[], mark: string | null = null) => {
  const presence = connectorPresenceOf(connectors, mark, RELEASE);
  return presence.kind === "no_pc" ? "no_pc" : presenceStatusOf(presence);
};

// Spec: #229: the top bar says whether the person's connector works, apart from the server, and
// offers the PC line's update; on Linux nothing else (no tray) says so.
describe("the connector's presence in the top bar", () => {
  it("offers a finished setup's outdated Linux PC its release's command, not the setup", () => {
    const outdated = pc("laptop", { runningVersion: "0.1.10" });
    expect(
      setupProgressOf({ isAdministrator: false, serverAddressConfigured: true, connectors: [outdated] }).complete,
    ).toBe(true);
    const presence = connectorPresenceOf([outdated], null, RELEASE);
    expect(presence).toMatchObject({
      kind: "this_pc",
      update: { version: "0.1.11", through: "installer", install: { kind: "command" } },
    });
    expect(statusOf([outdated])).toBe("outdated");
  });

  it("says not connected while the PC is offline, and connected once it reconnects", () => {
    expect(statusOf([pc("laptop", { online: false })])).toBe("offline");
    expect(statusOf([pc("laptop", { runningVersion: "0.1.11" })])).toBe("connected");
    // shows nothing without a paired PC: the setup leads there.
    expect(statusOf([])).toBe("no_pc");
  });

  it("speaks of the PC this browser is on among several, and of any of them while that is unknown", () => {
    const pcs = [pc("laptop", { online: false }), pc("desktop", { platformOs: "win32", runningVersion: "0.1.11" })];
    expect(connectorPresenceOf(pcs, null, RELEASE)).toEqual({ kind: "unknown_pc", anyOnline: true });
    expect(statusOf(pcs, "laptop")).toBe("offline");
    expect(statusOf(pcs, "desktop")).toBe("connected");
    expect(statusOf(pcs, "none")).toBe("connected");
  });
});
