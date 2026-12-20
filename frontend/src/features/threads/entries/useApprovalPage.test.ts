import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import { approvalTargetOf } from "./useApprovalPage";

const page = "http://127.0.0.1:52817/";

function connector(connectorId: string, online: boolean, approvalPageUrl: string | null): ListedConnector {
  return {
    connectorId,
    userId: "0192f0d0-1111-7000-8000-000000000001",
    state: "active",
    name: "fictional-pc",
    givenName: null,
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: "fictional-pc",
      platformOs: "win32",
      platformArch: "x64",
      connectorVersion: "0.1.0",
      keyFingerprint: "00:11",
    },
    pairedAt: "2026-10-21T08:00:00.000Z",
    revokedAt: null,
    status: {
      online,
      lastSeenAt: null,
      reportReceivedAt: null,
      runningVersion: null,
      agents: [],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl,
      agentsAtOnce: null,
    },
    hostedByServer: false,
  };
}

describe("the approval page a step's notice offers (connector.md TA-4)", () => {
  // ADR-0046 D-5: beside a failed session, the tested program is offered as the PC reports it now: a newer release
  // offers its own version, and a PC that no longer offers one (a rollback, the tested program now running) none.
  it("offers each agent's tested program by the version the PC reports now", () => {
    const reporting = (program: ListedConnector["status"]["agents"][number]["program"]): ListedConnector => {
      const listed = connector("host-pc", true, page);
      const agent = {
        agentId: "codex",
        status: "ready" as const,
        unavailableBecause: null,
        title: null,
        models: [],
        modelsObservedAt: null,
        defaultModelId: null,
        reasoningEfforts: [],
        catalogue: null,
        problem: null,
        omittedFacts: 0,
        program,
        accountChangeFailed: null,
      };
      return { ...listed, status: { ...listed.status, agents: [agent] } };
    };
    expect(
      approvalTargetOf(
        [reporting({ choice: "own", version: "0.167.2", testedVersion: "0.170.0", testedPresent: false })],
        "host-pc",
        null,
      )?.testedVersions,
    ).toEqual(new Map([["codex", "0.170.0"]]));
    expect(approvalTargetOf([reporting(null)], "host-pc", null)?.testedVersions).toEqual(new Map());
    const running = approvalTargetOf(
      [reporting({ choice: "bundled", version: "0.170.0", testedVersion: "0.170.0", testedPresent: true })],
      "host-pc",
      null,
    );
    expect(running?.testedVersions).toEqual(new Map());
    // An agent ID is the owner's name; one that names a property of every object finds no version either.
    expect(running?.testedVersions.get("constructor")).toBeUndefined();
  });

  it("is the Thread's connector's PC, when that connector is the viewer's own and online", () => {
    const own = [connector("host-pc", true, page), connector("other-pc", true, "http://127.0.0.1:40000/")];
    // The server asks that PC's connector to open its page there (F85), whichever PC this browser is on.
    expect(approvalTargetOf(own, "host-pc", null)).toEqual({
      connectorId: "host-pc",
      pc: "fictional-pc",
      pageServed: true,
      elsewhere: false,
      agentsAtOnce: null,
      agentTitles: {},
      testedVersions: new Map(),
    });
  });

  it("is offered to nobody else, and not while the connector is offline; a PC without its page is answered here only", () => {
    expect(approvalTargetOf([connector("host-pc", true, page)], null, null)).toBeNull();
    expect(approvalTargetOf([connector("my-pc", true, page)], "host-pc", null)).toBeNull();
    expect(approvalTargetOf([connector("host-pc", false, page)], "host-pc", null)).toBeNull();
    expect(approvalTargetOf([connector("host-pc", true, null)], "host-pc", null)).toMatchObject({ pageServed: false });
  });

  it("says it runs on another PC only when this browser is known to be elsewhere (TA-6)", () => {
    const own = [connector("host-pc", true, page), connector("other-pc", true, page)];
    expect(approvalTargetOf(own, "host-pc", "other-pc")).toMatchObject({ elsewhere: true });
    expect(approvalTargetOf(own, "host-pc", "none")).toMatchObject({ elsewhere: true });
    expect(approvalTargetOf(own, "host-pc", "host-pc")).toMatchObject({ elsewhere: false });
    // A mark for a PC that is gone says nothing, and neither does a single paired PC without one.
    expect(approvalTargetOf(own, "host-pc", "revoked-pc")).toMatchObject({ elsewhere: false });
    expect(approvalTargetOf([connector("host-pc", true, page)], "host-pc", null)).toMatchObject({ elsewhere: false });
  });
});
