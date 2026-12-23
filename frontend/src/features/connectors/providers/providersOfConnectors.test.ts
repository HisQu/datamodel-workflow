import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import type { ConnectorStatus, ReportedAgent, ReportedApiRoute } from "../../../api/connectorStatus";
import { providerCardsOf } from "./providersOfConnectors";

const AT = "2026-10-27T08:00:00.000Z";
const PAGE = "http://127.0.0.1:40123/";

function pc(id: string, status: Partial<ConnectorStatus>, extra: Partial<ListedConnector> = {}): ListedConnector {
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
      platformOs: "win32",
      platformArch: "x64",
      connectorVersion: "0.1.0",
      keyFingerprint: "00:11",
    },
    pairedAt: AT,
    revokedAt: null,
    status: {
      online: true,
      lastSeenAt: AT,
      reportReceivedAt: AT,
      runningVersion: "0.1.7",
      agents: [],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl: PAGE,
      agentsAtOnce: 5,
      ...status,
    },
    hostedByServer: false,
    ...extra,
  };
}

function agent(agentId: string, status: ReportedAgent["status"], models = 0): ReportedAgent {
  const offered = Array.from({ length: models }, (_, index) => ({
    modelId: `m${String(index)}`,
    displayName: `M${String(index)}`,
  }));
  return {
    agentId,
    status,
    unavailableBecause: status === "ready" ? null : status,
    title: null,
    models: offered,
    modelsObservedAt: null,
    defaultModelId: null,
    reasoningEfforts: [],
    catalogue: null,
    problem: status === "ready" ? null : "The agent asks for a login.",
    omittedFacts: 0,
    program: null,
    accountChangeFailed: null,
  };
}

const route: ReportedApiRoute = {
  routeId: "openai",
  status: "ready",
  baseUrlHost: "api.openai.com",
  keyPresent: false,
  models: [],
  api: "openai",
  providerState: null,
  unavailableBecause: "no_key",
  problem: null,
  omittedFacts: 0,
};

describe("one card per provider on the person's PCs (F49)", () => {
  it("joins an agent across PCs, claims one state only where its PCs agree (F86), and names every PC where it needs repair (OW-05)", () => {
    const cards = providerCardsOf([
      pc("one", { agents: [agent("codex", "ready", 8), agent("claude-code", "not_logged_in")] }),
      pc("two", {
        agents: [agent("claude-code", "not_logged_in"), agent("codex", "not_logged_in", 2)],
        apiRoutes: [route],
      }),
    ]);
    expect(cards.map((card) => [card.key, card.state, card.models, card.pcs.length])).toEqual([
      ["agent:claude-code", "needs_sign_in", 0, 2],
      ["agent:codex", null, 8, 2],
      ["api_key:openai", "needs_key", 0, 1],
    ]);
    // Ready on one PC does not hide the sign-in another PC needs; the card names that PC.
    expect(cards.map((card) => card.repairOn.map((onPc) => [onPc.pcLabel, onPc.hasPage]))).toEqual([
      [
        ["fictional-one", true],
        ["fictional-two", true],
      ],
      [["fictional-two", true]],
      [["fictional-two", true]],
    ]);
    // Only where an agent is signed in can it be signed out; an API key never is (IM-CONNECTORS).
    expect(cards.map((card) => card.accountOn.map((onPc) => onPc.pcLabel))).toEqual([[], ["fictional-one"], []]);
  });

  // Spec: connector.md, agent account state (orchestrator, 30 Nov): a failed sign-out or sign-in says why on its PC
  // while the PC reports it; the connector alone decides how long it holds.
  it("names a PC's failed sign-out or sign-in while the PC reports it, and nothing while it is offline", () => {
    const failed = (
      agentId: string,
      status: ReportedAgent["status"],
      cause: ReportedAgent["accountChangeFailed"],
    ): ReportedAgent => ({ ...agent(agentId, status), accountChangeFailed: cause });
    const cards = providerCardsOf([
      pc("one", {
        agents: [
          failed("codex", "ready", "sign_out_failed"),
          failed("claude-code", "not_logged_in", "sign_in_timed_out"),
        ],
      }),
      // The agent no longer starts: the PC still reports why its sign-out or sign-in failed.
      pc("three", {
        agents: [failed("codex", "failed", "sign_out_failed"), failed("claude-code", "failed", "sign_in_failed")],
      }),
      pc("asleep", { online: false, agents: [failed("codex", "ready", "sign_out_unsupported")] }),
    ]);
    expect(cards.map((card) => [card.key, card.pcs.map((onPc) => onPc.accountChangeFailed)])).toEqual([
      ["agent:claude-code", ["sign_in_timed_out", "sign_in_failed"]],
      ["agent:codex", ["sign_out_failed", "sign_out_failed", null]],
    ]);
  });

  it("offers no PC page while the PC is offline, and leaves out server hosts and revoked PCs", () => {
    const cards = providerCardsOf([
      pc("asleep", { online: false, agents: [agent("claude-code", "not_logged_in")] }),
      pc("server", { agents: [agent("server-only", "ready")] }, { hostedByServer: true }),
      pc("gone", { agents: [agent("revoked-only", "ready")] }, { state: "revoked" }),
    ]);
    expect(cards.map((card) => [card.key, card.state, card.repairOn.length])).toEqual([
      ["agent:claude-code", "offline", 0],
    ]);
  });

  // ADR-0046 D-5 (#203): the update button for an agent's program is in the app, on its card.
  it("names each connected PC's program and offers the tested version there where another runs or it is missing", () => {
    const withProgram = (program: ReportedAgent["program"]): ReportedAgent => ({
      ...agent("claude-code", "ready"),
      program,
    });
    const cards = providerCardsOf([
      pc("own", {
        agents: [withProgram({ choice: "own", version: "2.1.311", testedVersion: "2.1.300", testedPresent: false })],
      }),
      pc("tested", {
        agents: [withProgram({ choice: "bundled", version: "2.1.300", testedVersion: "2.1.300", testedPresent: true })],
      }),
      // Offline, its last report kept: the bundled program was missing there.
      pc("asleep", {
        online: false,
        agents: [
          {
            ...agent("claude-code", "not_installed"),
            program: { choice: "bundled", version: null, testedVersion: "2.1.300", testedPresent: false },
          },
        ],
      }),
    ]);
    const card = cards[0];
    expect(card?.pcs.map((onPc) => onPc.program?.choice ?? null)).toEqual(["own", "bundled", null]);
    expect(card?.testedOn.map((onPc) => onPc.pcLabel)).toEqual(["fictional-own"]);
  });
});
