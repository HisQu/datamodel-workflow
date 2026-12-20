import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import type { ConnectorStatus } from "../../../api/connectorStatus";
import { HOME_PATH } from "../../../shared/routing/appPaths";
import { signInDestination } from "./afterSignIn";
import { setupProgressOf, type SetupFacts } from "./setupProgress";
import { glowsFor } from "./useConnectorSetup";

const REPORT_AT = "2026-10-27T08:00:00.000Z";

function status(overrides: Partial<ConnectorStatus>): ConnectorStatus {
  return {
    online: false,
    lastSeenAt: null,
    reportReceivedAt: null,
    runningVersion: null,
    agents: [],
    apiRoutes: [],
    permissionProfiles: [],
    factSources: {},
    gta: null,
    approvalPageUrl: null,
    agentsAtOnce: null,
    ...overrides,
  };
}

function connector(
  id: string,
  connectorStatus: ConnectorStatus,
  extra: Partial<ListedConnector> = {},
): ListedConnector {
  return {
    connectorId: id,
    userId: "0192f0d0-1111-7000-8000-000000000001",
    state: "active",
    name: `fictional-${id}`,
    givenName: null,
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: `fictional-${id}`,
      platformOs: "linux",
      platformArch: "x64",
      connectorVersion: "0.1.0",
      keyFingerprint: "00:11",
    },
    pairedAt: REPORT_AT,
    revokedAt: null,
    status: connectorStatus,
    hostedByServer: false,
    ...extra,
  };
}

// The server's availability travels with each agent (CP-11); setup reads only that answer.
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
const SIGNED_OUT_AGENT = { ...READY_AGENT, status: "not_logged_in", unavailableBecause: "not_logged_in" } as const;
const facts = (connectors: readonly ListedConnector[], extra: Partial<SetupFacts> = {}): SetupFacts => ({
  isAdministrator: false,
  serverAddressConfigured: true,
  connectors,
  ...extra,
});

describe("how far the connector setup got (OB-1, OB-2)", () => {
  it("is the first required step not done", () => {
    expect(setupProgressOf(facts([], { serverAddressConfigured: false, isAdministrator: true })).phase).toBe(
      "needs_server_address",
    );
    expect(setupProgressOf(facts([], { serverAddressConfigured: false })).phase).toBe("waiting_for_server_address");
    expect(setupProgressOf(facts([])).phase).toBe("needs_pairing");
    expect(setupProgressOf(facts([connector("pc", status({ online: true }))])).phase).toBe("needs_first_report");
    expect(
      setupProgressOf(facts([connector("pc", status({ reportReceivedAt: REPORT_AT, agents: [SIGNED_OUT_AGENT] }))]))
        .phase,
    ).toBe("needs_route");
    const ready = setupProgressOf(
      facts([connector("pc", status({ reportReceivedAt: REPORT_AT, agents: [READY_AGENT] }))]),
    );
    expect(ready).toMatchObject({ phase: "ready", complete: true, pcConnectorOnline: false });
    // asks members for no address step once it is set, and shows them waiting while it is not.
    expect(setupProgressOf(facts([])).steps.server_address).toBe("not_applicable");
    expect(setupProgressOf(facts([], { serverAddressConfigured: false })).steps).toEqual({
      server_address: "waiting_for_administrator",
      pair: "to_do",
      start: "to_do",
      agents: "to_do",
    });
  });

  it("never counts a DMW server host or a revoked connector as this PC", () => {
    const serverHost = connector(
      "server",
      status({ online: true, reportReceivedAt: REPORT_AT, agents: [READY_AGENT] }),
      { hostedByServer: true },
    );
    const revoked = connector("old", status({ online: true, reportReceivedAt: REPORT_AT, agents: [READY_AGENT] }), {
      state: "revoked",
    });
    const progress = setupProgressOf(facts([serverHost, revoked]));
    expect(progress).toMatchObject({ phase: "needs_pairing", pcConnectorOnline: false, anyConnectorOnline: true });
  });
});

describe("the glow and the first sign-in (F32, OB-5)", () => {
  const notReady = setupProgressOf(facts([]));
  const online = setupProgressOf(facts([connector("pc", status({ online: true }))]));

  it("glows while the guide is active and this PC's connector is not connected", () => {
    expect(glowsFor({ guide: { state: "active", changedAt: REPORT_AT }, progress: notReady })).toBe(true);
    expect(glowsFor({ guide: { state: "active", changedAt: REPORT_AT }, progress: online })).toBe(false);
    expect(glowsFor({ guide: { state: "dismissed", changedAt: REPORT_AT }, progress: notReady })).toBe(false);
  });

  it("opens the guide once, only from home, and never over a return path such as a pairing link", () => {
    const fresh = { guide: { state: "not_introduced", changedAt: null }, progress: notReady } as const;
    expect(signInDestination(HOME_PATH, fresh)).toBe("/get-started");
    expect(signInDestination("/connectors/pair?user_code=WDJB-MJHT", fresh)).toBe(
      "/connectors/pair?user_code=WDJB-MJHT",
    );
    expect(signInDestination(HOME_PATH, { ...fresh, guide: { state: "active", changedAt: REPORT_AT } })).toBe(
      HOME_PATH,
    );
    const complete = setupProgressOf(
      facts([connector("pc", status({ reportReceivedAt: REPORT_AT, agents: [READY_AGENT] }))]),
    );
    expect(signInDestination(HOME_PATH, { ...fresh, progress: complete })).toBe(HOME_PATH);
    expect(signInDestination(HOME_PATH, null)).toBe(HOME_PATH);
  });
});
