import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import { isOlderRelease, updateOffer } from "./connectorUpdate";

function pc(options: { platformOs?: string; online?: boolean; runningVersion?: string | null; hostedByServer?: boolean } = {}): ListedConnector {
  return {
    connectorId: "fictional-pc", userId: "fictional-owner", state: "active",
    name: "Fictional laptop", givenName: null, toolApproval: "automatic",
    device: { label: "fictional-device", platformOs: options.platformOs ?? "win32", platformArch: "x64", connectorVersion: "0.1.0", keyFingerprint: "00:11" },
    pairedAt: "2026-10-21T08:00:00.000Z", revokedAt: null, hostedByServer: options.hostedByServer ?? false,
    status: {
      online: options.online ?? true, lastSeenAt: "2026-11-03T08:00:00.000Z", reportReceivedAt: "2026-11-03T08:00:00.000Z",
      runningVersion: options.runningVersion === undefined ? "0.1.7" : options.runningVersion,
      agents: [], apiRoutes: [], permissionProfiles: [], factSources: {}, gta: null, approvalPageUrl: null, agentsAtOnce: null,
    },
  };
}

// Spec: F159 (decisions-frontend.md): a connected PC whose connector is older than the server's
// release offers Update, which its tray installs; a PC without a tray gets the installer.
describe("what a PC's line offers about a newer connector release", () => {
  it("offers Update through the tray to a connected PC that runs an older release", () => {
    expect(updateOffer(pc(), "0.1.8")).toEqual({ version: "0.1.8", through: "tray" });
  });

  it("offers nothing when nothing is newer, and never an older release", () => {
    expect(updateOffer(pc(), "0.1.7")).toBeNull();
    expect(updateOffer(pc({ runningVersion: "0.2.0" }), "0.1.8")).toBeNull();
    expect(updateOffer(pc(), null)).toBeNull();
  });

  it("offers nothing to a PC that isn't connected, hasn't reported, or is the server's own host", () => {
    expect(updateOffer(pc({ online: false }), "0.1.8")).toBeNull();
    expect(updateOffer(pc({ runningVersion: null }), "0.1.8")).toBeNull();
    expect(updateOffer(pc({ hostedByServer: true }), "0.1.8")).toBeNull();
  });

  it("offers a Linux PC, which has no tray, the release's installer", () => {
    expect(updateOffer(pc({ platformOs: "linux" }), "0.1.8")).toEqual({ version: "0.1.8", through: "installer" });
  });

  it("compares releases by number, part by part", () => {
    expect(isOlderRelease("0.1.9", "0.1.10")).toBe(true);
    expect(isOlderRelease("0.10.0", "0.9.9")).toBe(false);
    expect(isOlderRelease("1.0.0", "1.0.0")).toBe(false);
    expect(isOlderRelease("0.1.7-test", "0.1.8")).toBe(false);
  });
});
