import { describe, expect, it } from "vitest";
import type { ConnectorDownload } from "../../api/connectorReleasesApi";
import { browserSystem, connectorPairingLink, offerFor, otherSystemsInstallers } from "./connectorLinks";

function download(os: string, arch: string, kind: ConnectorDownload["kind"] = "installer"): ConnectorDownload {
  return {
    os,
    arch,
    kind,
    file: `dmw-connector-0.2.0-${os}-${arch}`,
    size: 1,
    sha256: "ab",
    url: `https://dmw.example.invalid/${os}-${arch}`,
  };
}

const script = "https://dmw.example.invalid/connector/install.sh";
const macSafari = browserSystem("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)");
const windows = browserSystem("Mozilla/5.0 (Windows NT 10.0; Win64; x64)");
const linux = browserSystem("Mozilla/5.0 (X11; Linux x86_64)");

describe("the connector app's pairing link and downloads (CI-4.3, O-5, RE-7)", () => {
  it("names the server in a pairing link, and the account's ticket when it has one (F122)", () => {
    expect(connectorPairingLink("https://dmw.example.invalid", null)).toBe(
      "dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid",
    );
    expect(connectorPairingLink("https://dmw.example.invalid", "dmwp_fictional-ticket")).toBe(
      "dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid&ticket=dmwp_fictional-ticket",
    );
  });

  it("offers Linux and macOS the install command, which picks the CPU, and Windows its installer", () => {
    const downloads = [
      download("windows", "x86_64"),
      download("darwin", "aarch64", "package"),
      download("linux", "x86_64", "package"),
    ];
    const command = { kind: "command", command: `curl -fsSL ${script} | sh` };
    expect(offerFor({ downloads, installScript: script }, macSafari)).toEqual(command);
    expect(offerFor({ downloads, installScript: script }, linux)).toEqual(command);
    expect(offerFor({ downloads, installScript: script }, windows)).toEqual({
      kind: "installer",
      download: downloads[0],
    });
    // A server that serves no script offers no command, whatever the release holds.
    expect(offerFor({ downloads, installScript: null }, linux)).toEqual({ kind: "none" });
  });

  it("lists under Other systems only the other systems' installers, not a Mac's app beside its command", () => {
    const downloads = [
      download("windows", "x86_64"),
      download("darwin", "aarch64"),
      download("darwin", "aarch64", "package"),
    ];
    const onMac = offerFor({ downloads, installScript: script }, macSafari);
    expect(otherSystemsInstallers(downloads, macSafari, onMac).map((offered) => offered.os)).toEqual(["windows"]);
    const onWindows = offerFor({ downloads, installScript: script }, windows);
    expect(otherSystemsInstallers(downloads, windows, onWindows).map((offered) => offered.os)).toEqual(["darwin"]);
    // Where nothing was offered first, this system's own installers are the way.
    const twoMacs = [download("darwin", "x86_64"), download("darwin", "aarch64")];
    expect(
      otherSystemsInstallers(twoMacs, macSafari, offerFor({ downloads: twoMacs, installScript: null }, macSafari)),
    ).toHaveLength(2);
  });

  it("guesses no CPU: of a Mac's two installers, it offers neither first", () => {
    const downloads = [download("darwin", "x86_64"), download("darwin", "aarch64")];
    expect(offerFor({ downloads, installScript: null }, macSafari)).toEqual({ kind: "none" });
    expect(offerFor({ downloads: [downloads[1] as ConnectorDownload], installScript: null }, macSafari).kind).toBe(
      "installer",
    );
    expect(browserSystem("Mozilla/5.0 (Linux; Android 14)")).toBeNull();
  });
});
