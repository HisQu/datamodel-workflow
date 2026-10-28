import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import { approvalPcOf } from "./useApprovalPage";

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
  it("names the hosting PC (OW-06)", () => {
    expect(approvalPcOf([connector("host-pc", true, page, "Desk PC"), connector("other-pc", true, page, "Laptop")], "host-pc")).toBe("Desk PC");
  });

  it("names nobody's PC to anyone else, nor while the connector is offline or reports no page", () => {
    expect(approvalPcOf([connector("host-pc", true, page)], null)).toBeNull();
    expect(approvalPcOf([connector("my-pc", true, page)], "host-pc")).toBeNull();
    expect(approvalPcOf([connector("host-pc", false, page)], "host-pc")).toBeNull();
    expect(approvalPcOf([connector("host-pc", true, null)], "host-pc")).toBeNull();
  });
});
