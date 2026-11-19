import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { bundledProgramPath, pinnedDownloadOf, type BundledProgram } from "../../src/agentPrograms/bundledPrograms.js";
import { agentProgramOf, claudeAdapter } from "../../src/config/agentCatalogue.js";
import { silentLogger } from "../../src/logging/logger.js";
import { downloadPinned, PinnedDownloads, pinnedProgramPath, type PinnedDownload } from "../../src/packaged/pinnedDownloads.js";
import { temporaryDirectory } from "../support/fixtures.js";

const tar = process.platform === "win32" ? path.join(process.env["SystemRoot"] ?? "C:\\Windows", "System32", "tar.exe") : "tar";
const executable = process.platform === "win32" ? "claude.exe" : "claude";

/** A fictional npm package holding a fictional program, as the registry would serve it. */
function fictionalPackage(): Buffer {
  const source = temporaryDirectory("fictional-package");
  fs.mkdirSync(path.join(source, "package"));
  fs.writeFileSync(path.join(source, "package", executable), "a fictional program");
  const archive = path.join(source, "package.tgz");
  execFileSync(tar, ["-czf", archive, "-C", source, "package"]);
  return fs.readFileSync(archive);
}

function bundledAt(dataDirectory: string, bytes: Buffer, integrity = `sha512-${createHash("sha512").update(bytes).digest("base64")}`): BundledProgram {
  const program = agentProgramOf({ adapter: claudeAdapter });
  if (program === null) throw new Error("no program");
  const folder = path.join(dataDirectory, "agent-programs", "fictional-1.0.0", "package");
  return { program, packageName: "fictional", version: "1.0.0", releaseVersion: "1.0.0", tarballUrl: "https://registry.example/fictional.tgz", integrity, folder };
}

function serving(bytes: Buffer): typeof fetch {
  return vi.fn(() => Promise.resolve(new Response(new Uint8Array(bytes), { headers: { "content-length": String(bytes.byteLength) } })));
}

const options = (fetchFunction: typeof fetch) => ({ signal: new AbortController().signal, fetch: fetchFunction, tar, onProgress: () => undefined });

describe("downloading a pinned program (plan CI-5)", () => {
  it("unpacks a bundled agent program into its folder once its hash matches the lockfile, and leaves no parts", async () => {
    const dataDirectory = temporaryDirectory("bundled-download");
    const bytes = fictionalPackage();
    const bundled = bundledAt(dataDirectory, bytes);
    const progress: number[] = [];
    await downloadPinned(pinnedDownloadOf(bundled), { ...options(serving(bytes)), onProgress: (received) => progress.push(received) });
    expect(bundledProgramPath(bundled)).toBe(path.join(bundled.folder, executable));
    expect(progress.at(-1)).toBe(bytes.byteLength);
    expect(fs.readdirSync(path.join(dataDirectory, "agent-programs"))).toEqual(["fictional-1.0.0"]);
  });

  it("refuses an archive that does not match its pin, unpacking nothing", async () => {
    const dataDirectory = temporaryDirectory("bundled-mismatch");
    const bundled = bundledAt(dataDirectory, fictionalPackage(), "sha512-bm90IHRoaXMgcGFja2FnZQ==");
    await expect(downloadPinned(pinnedDownloadOf(bundled), options(serving(fictionalPackage())))).rejects.toThrow(/does not match its pinned digest/);
    expect(fs.readdirSync(path.join(dataDirectory, "agent-programs"))).toEqual([]);
  });

  it.runIf(process.platform === "win32")("unpacks a zip pinned by sha256, as uv's Windows release is", async () => {
    const source = temporaryDirectory("fictional-zip");
    fs.writeFileSync(path.join(source, "uv.exe"), "a fictional uv");
    const archive = path.join(source, "uv.zip");
    execFileSync(tar, ["-a", "-cf", archive, "-C", source, "uv.exe"]);
    const bytes = fs.readFileSync(archive);
    const download: PinnedDownload = {
      name: "uv", version: "0.0.1", url: "https://releases.example/uv.zip", executable: "uv.exe",
      integrity: `sha256-${createHash("sha256").update(bytes).digest("base64")}`, folder: path.join(temporaryDirectory("uv-download"), "uv-0.0.1"),
    };
    await downloadPinned(download, options(serving(bytes)));
    expect(pinnedProgramPath(download)).toBe(path.join(download.folder, "uv.exe"));
  });

  it("fails for a folder whose program has gone, without downloading, so a chosen program is not fetched again and again", async () => {
    const dataDirectory = temporaryDirectory("bundled-program-gone");
    const bundled = bundledAt(dataDirectory, fictionalPackage());
    fs.mkdirSync(bundled.folder, { recursive: true });
    const registry = serving(fictionalPackage());
    await expect(downloadPinned(pinnedDownloadOf(bundled), options(registry))).rejects.toThrow(/without its program/);
    expect(registry).not.toHaveBeenCalled();
  });

  it("downloads only when started, tells its state, and may start again after a failure", async () => {
    const dataDirectory = temporaryDirectory("bundled-downloads");
    const bytes = fictionalPackage();
    const pinned = pinnedDownloadOf(bundledAt(dataDirectory, bytes));
    const failing = new PinnedDownloads({ logger: silentLogger, fetch: vi.fn(() => Promise.resolve(new Response(null, { status: 503 }))), tar });
    expect(failing.status(pinned).state).toBe("idle");
    expect(failing.start(pinned, () => undefined)).toBe(true);
    await failing.ended(pinned);
    expect(failing.status(pinned)).toMatchObject({ state: "failed", problem: "the download answered 503" });

    const downloads = new PinnedDownloads({ logger: silentLogger, fetch: serving(bytes), tar });
    const finished = new Promise<void>((resolve) => { expect(downloads.start(pinned, resolve)).toBe(true); });
    await finished;
    expect(downloads.status(pinned).state).toBe("idle");
    expect(pinnedProgramPath(pinned)).not.toBeNull();
  });

  it("installs a destination once while it runs, whoever asks for it (batch-10 audit BA10-04)", async () => {
    const dataDirectory = temporaryDirectory("bundled-alias");
    const bytes = fictionalPackage();
    const registry = serving(bytes);
    const downloads = new PinnedDownloads({ logger: silentLogger, fetch: registry, tar });
    // Two agents of one adapter resolve to the same package folder, each with its own lookup.
    const first = pinnedDownloadOf(bundledAt(dataDirectory, bytes));
    const second = pinnedDownloadOf(bundledAt(dataDirectory, bytes));
    expect(downloads.start(first, () => undefined)).toBe(true);
    expect(downloads.start(second, () => undefined)).toBe(false);
    expect(downloads.status(second).state).toBe("downloading");
    await downloads.ended(second);
    expect(registry).toHaveBeenCalledTimes(1);
    expect(downloads.status(second).state).toBe("idle");
    expect(pinnedProgramPath(second)).not.toBeNull();
  });
});
