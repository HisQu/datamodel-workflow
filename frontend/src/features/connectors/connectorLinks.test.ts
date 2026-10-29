import { describe, expect, it } from "vitest";
import type { ConnectorDownload } from "../../api/connectorReleasesApi";
import { browserSystem, connectorPairingLink, downloadFor } from "./connectorLinks";

function download(os: string, arch: string): ConnectorDownload {
  return { os, arch, file: `dmw-connector-0.2.0-${os}-${arch}`, size: 1, sha256: "ab", url: `https://dmw.example.invalid/${os}-${arch}` };
}

describe("the connector app's pairing link and downloads (CI-4.3, O-5)", () => {
  it("names the server in a pairing link, and the account's ticket when it has one (F122)", () => {
    expect(connectorPairingLink("https://dmw.example.invalid", null)).toBe("dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid");
    expect(connectorPairingLink("https://dmw.example.invalid", "dmwp_fictional-ticket")).toBe(
      "dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid&ticket=dmwp_fictional-ticket",
    );
  });

  it("offers the installer of the browser's own system, Apple Silicon first on a Mac", () => {
    const downloads = [download("windows", "x86_64"), download("darwin", "x86_64"), download("darwin", "aarch64")];
    expect(downloadFor(downloads, browserSystem("Mozilla/5.0 (Windows NT 10.0; Win64; x64)"))?.os).toBe("windows");
    expect(downloadFor(downloads, browserSystem("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"))?.arch).toBe("aarch64");
    expect(downloadFor(downloads, browserSystem("Mozilla/5.0 (X11; Linux x86_64)"))).toBeNull();
    expect(browserSystem("Mozilla/5.0 (Linux; Android 14)")).toBeNull();
  });
});
