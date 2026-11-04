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
    device: { label: "fictional-pc", platformOs: "win32", platformArch: "x64", connectorVersion: "0.1.0", keyFingerprint: "00:11" },
    pairedAt: "2026-10-21T08:00:00.000Z",
    revokedAt: null,
    status: { online, lastSeenAt: null, reportReceivedAt: null, runningVersion: null, agents: [], apiRoutes: [], permissionProfiles: [], factSources: {}, gta: null, approvalPageUrl, agentsAtOnce: null },
    hostedByServer: false,
  };
}

describe("the approval page a step's notice offers (connector.md TA-4)", () => {
  it("is the Thread's connector's PC, when that connector is the viewer's own and online", () => {
    const own = [connector("host-pc", true, page), connector("other-pc", true, "http://127.0.0.1:40000/")];
    // The server asks that PC's connector to open its page there (F85), whichever PC this browser is on.
    expect(approvalTargetOf(own, "host-pc", null)).toEqual({ connectorId: "host-pc", pc: "fictional-pc", pageServed: true, elsewhere: false, agentsAtOnce: null, agentTitles: {} });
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
