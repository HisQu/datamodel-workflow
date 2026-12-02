import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { gtaInstaller } from "../../src/gta/gtaInstallation.js";
import { silentLogger } from "../../src/logging/logger.js";
import { PinnedDownloads } from "../../src/packaged/pinnedDownloads.js";
import { pinnedUvOf, UvProgram, uvVersionNotRecognised, uvVersionOf } from "../../src/tools/python/uvProgram.js";
import { temporaryDirectory } from "../support/fixtures.js";

const tar = process.platform === "win32" ? path.join(process.env["SystemRoot"] ?? "C:\\Windows", "System32", "tar.exe") : "tar";
const uvName = process.platform === "win32" ? "uv.exe" : "uv";

/** A fictional uv release archive for this system, as uv's GitHub release would serve it. */
function fictionalRelease(): Buffer {
  const source = temporaryDirectory("fictional-uv-release");
  fs.mkdirSync(path.join(source, "uv-fictional"));
  fs.writeFileSync(path.join(source, "uv-fictional", uvName), "a fictional uv");
  const archive = path.join(source, "release.tar.gz");
  execFileSync(tar, ["-czf", archive, "-C", source, "uv-fictional"]);
  return fs.readFileSync(archive);
}

function versionsPinning(bytes: Buffer, sha256 = createHash("sha256").update(bytes).digest("hex")): string {
  return `[[tool]]
name = "uv"
version = "0.0.1"

[[connector_tool]]
name = "uv"
os = "${process.platform}"
cpu = "${process.arch}"
url = "https://releases.example/uv-0.0.1.tar.gz"
sha256 = "${sha256}"
`;
}

function serving(bytes: Buffer): typeof fetch {
  return vi.fn(() => Promise.resolve(new Response(new Uint8Array(bytes), { headers: { "content-length": String(bytes.byteLength) } })));
}

describe("uv on demand (plan CI-4.6)", () => {
  it("pins the uv of the versions file for each released system, and none elsewhere", () => {
    const versions = fs.readFileSync(new URL("../../../versions.toml", import.meta.url), "utf8");
    const windows = pinnedUvOf("D:/data", versions, { platform: "win32", arch: "x64" });
    expect(windows).toMatchObject({ name: "uv", executable: "uv.exe", url: expect.stringMatching(/\/download\/[0-9.]+\/uv-x86_64-pc-windows-msvc\.zip$/) as unknown });
    expect(windows?.integrity).toMatch(/^sha256-[A-Za-z0-9+/]{43}=$/);
    expect(pinnedUvOf("D:/data", versions, { platform: "darwin", arch: "arm64" })?.executable).toBe("uv");
    expect(pinnedUvOf("D:/data", versions, { platform: "linux", arch: "riscv64" })).toBeNull();
  });

  it.each([["x64", "x86_64"], ["arm64", "aarch64"]])("resolves a pinned glibc uv on Linux %s without a host uv (CL-1)", (arch, target) => {
    const versions = fs.readFileSync(new URL("../../../versions.toml", import.meta.url), "utf8");
    expect(pinnedUvOf("/data", versions, { platform: "linux", arch })).toMatchObject({
      name: "uv", executable: "uv",
      url: expect.stringMatching(new RegExp(`/uv-${target}-unknown-linux-gnu\\.tar\\.gz$`)) as unknown,
      integrity: expect.stringMatching(/^sha256-[A-Za-z0-9+/]{43}=$/) as unknown,
    });
  });

  it("downloads the pinned uv when a tool first needs it, on a PC without one", async () => {
    const dataDirectory = temporaryDirectory("uv-on-demand");
    const bytes = fictionalRelease();
    const fetchRelease = serving(bytes);
    const uv = new UvProgram(pinnedUvOf(dataDirectory, versionsPinning(bytes)), new PinnedDownloads({ logger: silentLogger, fetch: fetchRelease, tar }));
    expect(uv.runtimeVersion).toBe("uv 0.0.1");
    expect(uv.readiness()).toMatchObject({ kind: "not_downloaded", version: "uv 0.0.1" });
    const program = await uv.ensure(new AbortController().signal);
    expect(path.basename(program)).toBe(uvName);
    expect(uv.readiness()).toEqual({ kind: "ready", version: "uv 0.0.1" });
    await uv.ensure(new AbortController().signal);
    // One download; the other request is the page's size question.
    const downloads = vi.mocked(fetchRelease).mock.calls.filter(([, init]) => init?.method !== "HEAD");
    expect(downloads).toHaveLength(1);
  });

  it("stays refused when the download does not match its pin, and says so on the page", async () => {
    const dataDirectory = temporaryDirectory("uv-mismatch");
    const bytes = fictionalRelease();
    const pinned = pinnedUvOf(dataDirectory, versionsPinning(bytes, "0".repeat(64)));
    const uv = new UvProgram(pinned, new PinnedDownloads({ logger: silentLogger, fetch: serving(bytes), tar }));
    // The Run gets DMW's sentence; the cause stays on the PC, in the log and on the page (D-4).
    await expect(uv.ensure(new AbortController().signal)).rejects.toMatchObject({
      message: "uv 0.0.1 could not be downloaded to this PC: it does not match the digest DMW pins.",
      setupCause: null,
      uvMessage: expect.stringMatching(/does not match its pinned digest/) as unknown,
    });
    expect(uv.readiness()).toMatchObject({ kind: "failed", problem: expect.stringMatching(/does not match its pinned digest/) as unknown });
    expect(fs.existsSync(pinned?.folder ?? "")).toBe(false);
  });

  // Spec: #206, #207: only a download that could not reach the network tells the Run to check the internet.
  it("tells a uv download the network did not reach from a refused one", async () => {
    const bytes = fictionalRelease();
    const offline = vi.fn(() => Promise.reject(new TypeError("fetch failed", { cause: new Error("getaddrinfo ENOTFOUND github.com") })));
    const uv = new UvProgram(pinnedUvOf(temporaryDirectory("uv-offline"), versionsPinning(bytes)), new PinnedDownloads({ logger: silentLogger, fetch: offline, tar }));
    await expect(uv.ensure(new AbortController().signal)).rejects.toMatchObject({ message: "uv 0.0.1 could not be downloaded to this PC: the network did not answer.", setupCause: "network" });
    // A host that answered is not the PC's internet: the Run gets its status, a checked number.
    const refusing = vi.fn(() => Promise.resolve(new Response(null, { status: 403 })));
    const refused = new UvProgram(pinnedUvOf(temporaryDirectory("uv-refused"), versionsPinning(bytes)), new PinnedDownloads({ logger: silentLogger, fetch: refusing, tar }));
    await expect(refused.ensure(new AbortController().signal)).rejects.toMatchObject({ message: "uv 0.0.1 could not be downloaded to this PC: its host answered HTTP 403.", setupCause: null });
  });

  // Johannes, 17 Nov 09:07: the connector always uses its own pinned uv, never the PC's.
  it("installs GTA with the pinned uv; a connector.toml from before that names the PC's own uv still loads (BA12-04)", async () => {
    const dataDirectory = temporaryDirectory("gta-uv-on-demand");
    const bytes = fictionalRelease();
    const fetchRelease = serving(bytes);
    const uv = new UvProgram(pinnedUvOf(dataDirectory, versionsPinning(bytes)), new PinnedDownloads({ logger: silentLogger, fetch: fetchRelease, tar }));
    // A file from before names a uv that starts; it loads without it, and nothing reads it.
    const configuration = parseConfiguration(`[tool_runtimes.python]\nenabled = false\nuv = '${process.execPath}'\n`, "fictional.toml");
    expect(configuration.tool_runtimes.python).not.toHaveProperty("uv");
    // The fictional uv is no program, so the install fails after the download.
    await expect(gtaInstaller(configuration, dataDirectory, silentLogger, uv)(new AbortController().signal)).rejects.toThrow();
    expect(vi.mocked(fetchRelease).mock.calls.filter(([, init]) => init?.method !== "HEAD")).toHaveLength(1);
    expect(uv.readiness()).toEqual({ kind: "ready", version: "uv 0.0.1" });
  });

  it("offers no Python where DMW pins no uv for the system", async () => {
    const uv = new UvProgram(null, new PinnedDownloads({ logger: silentLogger }));
    expect(uv.runtimeVersion).toBeNull();
    expect(uv.readiness()).toEqual({ kind: "unavailable" });
    expect(uv.download()).toBe(false);
    await expect(uv.ensure(new AbortController().signal)).rejects.toThrow(/pins no uv for this system/);
  });

  // Spec: D-4 of the connector-setup draft (15 Nov 09:41): a run report names uv's version as a checked token,
  // never the program's own text. A result journaled by a connector that ran the PC's own uv (up to 0.1.11)
  // is resent with this token (`resentResults`).
  it.each([
    ["uv 0.9.17 (b0b2e1a 2025-12-01)", "uv 0.9.17"],
    ["uv 0.10.0-rc.1", "uv 0.10.0-rc.1"],
    ["uv Bearer abc0123456789", uvVersionNotRecognised],
    ["warning: C:\\Users\\Fictional\\uv.toml is invalid\nuv 0.9.17", uvVersionNotRecognised],
  ])("reads the run report's uv version %j as %j", (banner, version) => {
    expect(uvVersionOf(banner)).toBe(version);
  });
});
