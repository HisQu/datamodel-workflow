import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import { approvalTargetOf } from "./useApprovalPage";

const page = "http://127.0.0.1:52817/";

function connector(connectorId: string, online: boolean, approvalPageUrl: string | null, label = "fictional-pc"): ListedConnector {
  return {
    connectorId,
    userId: "0192f0d0-1111-7000-8000-000000000001",
    state: "active",
    device: { label, platformOs: "win32", platformArch: "x64", connectorVersion: "0.1.0", keyFingerprint: "00:11" },
    pairedAt: "2026-10-21T08:00:00.000Z",
    revokedAt: null,
    status: { online, lastSeenAt: null, reportReceivedAt: null, agents: [], apiRoutes: [], permissionProfiles: [], factSources: {}, gta: null, approvalPageUrl },
    hostedByServer: false,
  };
}

describe("where a step's notice sends the host to approve a tool (connector.md TA-4)", () => {
  it("names the hosting PC, and links to its app only when no other PC's app could answer (OW-06)", () => {
    // The DMW Connector app on the host's PC opens its page there, signed in (CI-4.8).
    expect(approvalTargetOf([connector("host-pc", true, page, "Desk PC")], "host-pc")).toEqual({ pc: "Desk PC", link: "dmw-connector://approvals" });
    // With another PC of the viewer's, the browser may run there, and that PC's app would answer.
    const two = [connector("host-pc", true, page, "Desk PC"), connector("other-pc", false, null, "Laptop")];
    expect(approvalTargetOf(two, "host-pc")).toEqual({ pc: "Desk PC", link: null });
  });

  it("is offered to nobody else, and not while the connector is offline or reports no page", () => {
    expect(approvalTargetOf([connector("host-pc", true, page)], null)).toBeNull();
    expect(approvalTargetOf([connector("my-pc", true, page)], "host-pc")).toBeNull();
    expect(approvalTargetOf([connector("host-pc", false, page)], "host-pc")).toBeNull();
    expect(approvalTargetOf([connector("host-pc", true, null)], "host-pc")).toBeNull();
  });
});
