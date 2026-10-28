import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { bundledProgramPath, type BundledProgram } from "../../src/agentPrograms/bundledPrograms.js";
import { BundledProgramDownloads, downloadBundledProgram } from "../../src/agentPrograms/programDownload.js";
import { agentProgramOf, claudeAdapter } from "../../src/config/agentCatalogue.js";
import { silentLogger } from "../../src/logging/logger.js";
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
  return { program, packageName: "fictional", version: "1.0.0", tarballUrl: "https://registry.example/fictional.tgz", integrity, folder };
}

function serving(bytes: Buffer): typeof fetch {
  return vi.fn(() => Promise.resolve(new Response(new Uint8Array(bytes), { headers: { "content-length": String(bytes.byteLength) } })));
}

describe("downloading the bundled program, once the PC owner confirms (plan CI-5)", () => {
  it("unpacks the pinned package into its folder once its hash matches the lockfile, and leaves no parts", async () => {
    const dataDirectory = temporaryDirectory("bundled-download");
    const bytes = fictionalPackage();
    const bundled = bundledAt(dataDirectory, bytes);
    const progress: number[] = [];
    await downloadBundledProgram(bundled, { signal: new AbortController().signal, fetch: serving(bytes), tar, onProgress: (received) => progress.push(received) });
    expect(bundledProgramPath(bundled)).toBe(path.join(bundled.folder, executable));
    expect(progress.at(-1)).toBe(bytes.byteLength);
    expect(fs.readdirSync(path.join(dataDirectory, "agent-programs"))).toEqual(["fictional-1.0.0"]);
  });

  it("refuses a package that does not match the lockfile, unpacking nothing", async () => {
    const dataDirectory = temporaryDirectory("bundled-mismatch");
    const bundled = bundledAt(dataDirectory, fictionalPackage(), "sha512-bm90IHRoaXMgcGFja2FnZQ==");
    await expect(downloadBundledProgram(bundled, { signal: new AbortController().signal, fetch: serving(fictionalPackage()), tar, onProgress: () => undefined })).rejects.toThrow(/does not match/);
    expect(fs.readdirSync(path.join(dataDirectory, "agent-programs"))).toEqual([]);
  });

  it("fails for a folder whose program has gone, without downloading, so a chosen program is not fetched again and again", async () => {
    const dataDirectory = temporaryDirectory("bundled-program-gone");
    const bundled = bundledAt(dataDirectory, fictionalPackage());
    fs.mkdirSync(bundled.folder, { recursive: true });
    const registry = serving(fictionalPackage());
    await expect(downloadBundledProgram(bundled, { signal: new AbortController().signal, fetch: registry, tar, onProgress: () => undefined })).rejects.toThrow(/without its program/);
    expect(registry).not.toHaveBeenCalled();
  });

  it("downloads only when started, tells its state, and may start again after a failure", async () => {
    const dataDirectory = temporaryDirectory("bundled-downloads");
    const bytes = fictionalPackage();
    const bundled = bundledAt(dataDirectory, bytes);
    const failing = new BundledProgramDownloads({ logger: silentLogger, fetch: vi.fn(() => Promise.resolve(new Response(null, { status: 503 }))), tar });
    expect(failing.status("claude-code").state).toBe("idle");
    expect(failing.start("claude-code", bundled, () => undefined)).toBe(true);
    expect(failing.start("claude-code", bundled, () => undefined)).toBe(false);
    await vi.waitFor(() => { expect(failing.status("claude-code")).toMatchObject({ state: "failed", problem: "the download answered 503" }); });

    const downloads = new BundledProgramDownloads({ logger: silentLogger, fetch: serving(bytes), tar });
    const finished = new Promise<void>((resolve) => { expect(downloads.start("claude-code", bundled, resolve)).toBe(true); });
    await finished;
    expect(downloads.status("claude-code").state).toBe("idle");
    expect(bundledProgramPath(bundled)).not.toBeNull();
  });
});
