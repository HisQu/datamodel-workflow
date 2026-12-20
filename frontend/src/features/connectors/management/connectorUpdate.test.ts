import { describe, expect, it } from "vitest";
import type { ConnectorDownload, ConnectorDownloads } from "../../../api/connectorReleasesApi";
import type { ListedConnector } from "../../../api/connectorsApi";
import { isOlderRelease, updateOffer } from "./connectorUpdate";

function pc(
  options: {
    platformOs?: string;
    platformArch?: string;
    online?: boolean;
    runningVersion?: string | null;
    hostedByServer?: boolean;
  } = {},
): ListedConnector {
  return {
    connectorId: "fictional-pc",
    userId: "fictional-owner",
    state: "active",
    name: "Fictional laptop",
    givenName: null,
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: "fictional-device",
      platformOs: options.platformOs ?? "win32",
      platformArch: options.platformArch ?? "x64",
      connectorVersion: "0.1.0",
      keyFingerprint: "00:11",
    },
    pairedAt: "2026-10-21T08:00:00.000Z",
    revokedAt: null,
    hostedByServer: options.hostedByServer ?? false,
    status: {
      online: options.online ?? true,
      lastSeenAt: "2026-11-03T08:00:00.000Z",
      reportReceivedAt: "2026-11-03T08:00:00.000Z",
      runningVersion: options.runningVersion === undefined ? "0.1.7" : options.runningVersion,
      agents: [],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl: null,
      agentsAtOnce: null,
    },
  };
}

const SCRIPT = "https://dmw.example.invalid/connector/install.sh";
const LINUX_COMMAND = { kind: "command", command: `curl -fsSL ${SCRIPT} | sh` };

function release(version: string, installScript: string | null = SCRIPT): ConnectorDownloads {
  const file = (os: string, kind: ConnectorDownload["kind"]): ConnectorDownload => ({
    os,
    arch: "x86_64",
    kind,
    file: `dmw-connector-${version}-${os}`,
    size: 1,
    sha256: "ab",
    url: `https://dmw.example.invalid/${version}/${os}`,
  });
  return { version, installScript, downloads: [file("windows", "installer"), file("linux", "package")] };
}

// Spec: F159 (decisions-frontend.md), #226, #232: a connected PC whose connector is older than
// the server's release offers Update, which its tray installs; a PC without a tray gets that
// release's own installer or command for the PC's system, never the setup it already finished.
describe("what a PC's line offers about a newer connector release", () => {
  it("offers Update through the tray to a connected PC that runs an older release, with its installer as the fallback", () => {
    const offered = release("0.1.8");
    expect(updateOffer(pc(), offered)).toEqual({
      version: "0.1.8",
      through: "tray",
      install: { kind: "installer", download: offered.downloads[0] },
    });
    // follows the server's release when it rolls over to a newer one.
    {
      const linux = pc({ platformOs: "linux", runningVersion: "0.1.8" });
      expect(updateOffer(linux, release("0.1.8"))).toBeNull();
      expect(updateOffer(linux, release("0.1.9"))).toEqual({
        version: "0.1.9",
        through: "installer",
        install: LINUX_COMMAND,
      });
      const next = release("0.1.9");
      expect(updateOffer(pc({ runningVersion: "0.1.8" }), next)?.install).toEqual({
        kind: "installer",
        download: next.downloads[0],
      });
    }
  });

  it("offers nothing when nothing is newer, and never an older release", () => {
    expect(updateOffer(pc(), release("0.1.7"))).toBeNull();
    expect(updateOffer(pc({ runningVersion: "0.2.0" }), release("0.1.8"))).toBeNull();
    expect(updateOffer(pc(), null)).toBeNull();
    expect(updateOffer(pc(), { version: null, downloads: [], installScript: null })).toBeNull();
  });

  it("offers nothing to a PC that isn't connected, hasn't reported, or is the server's own host", () => {
    expect(updateOffer(pc({ online: false }), release("0.1.8"))).toBeNull();
    expect(updateOffer(pc({ runningVersion: null }), release("0.1.8"))).toBeNull();
    expect(updateOffer(pc({ hostedByServer: true }), release("0.1.8"))).toBeNull();
  });

  it("offers a Linux PC, which has no tray, the release's install command for Linux", () => {
    expect(updateOffer(pc({ platformOs: "linux" }), release("0.1.8"))).toEqual({
      version: "0.1.8",
      through: "installer",
      install: LINUX_COMMAND,
    });
    // Without the install script, the release has nothing a Linux PC can run, and says so.
    expect(updateOffer(pc({ platformOs: "linux" }), release("0.1.8", null))?.install).toEqual({ kind: "none" });
  });

  it("offers an ARM Linux PC nothing from a release that has only an x86-64 package: the script would refuse it", () => {
    expect(updateOffer(pc({ platformOs: "linux", platformArch: "arm64" }), release("0.1.8"))?.install).toEqual({
      kind: "none",
    });
  });

  it("compares releases by number, part by part", () => {
    expect(isOlderRelease("0.1.9", "0.1.10")).toBe(true);
    expect(isOlderRelease("0.10.0", "0.9.9")).toBe(false);
    expect(isOlderRelease("1.0.0", "1.0.0")).toBe(false);
    expect(isOlderRelease("0.1.7-test", "0.1.8")).toBe(false);
  });
});
