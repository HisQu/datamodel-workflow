import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

// Real Git on a busy Windows PC can take longer than the default 15 seconds.
vi.setConfig({ testTimeout: 120_000 });

import { silentLogger } from "../../src/logging/logger.js";
import { httpSourceInputReader } from "../../src/turns/sourceInputRead.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { prepareRunFolder } from "../../src/tools/runFolder.js";
import { SourceInputCache } from "../../src/tools/sourceInputs/cache.js";
import { gitTreeId } from "../../src/tools/sourceInputs/gitTree.js";
import { listingDigestOf, stageSourceVersions } from "../../src/tools/sourceInputs/sourceVersions.js";
import { frozenSourceVersion, plainSourcePath, type FrozenSourceVersion, type SourceInputReader, type SourceTreeEntry } from "../../src/tools/sourceInputs/types.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import type { JsonValue, ToolRunSpecification } from "../../src/tools/toolRunTypes.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { fixtureSourceReader, sourceVersionRepository } from "../support/sourceFixtures.js";

function gitIsInstalled(): boolean {
  try { execFileSync("git", ["--version"], { stdio: "ignore", windowsHide: true }); return true; }
  catch { return false; }
}

const files = new Map<string, Buffer>([
  ["selected/binary.dat", Buffer.from([0, 255, 128, 13, 10])],
  ["selected/nested/run.sh", Buffer.from("#!/bin/sh\necho fictional\n")],
  ["selected/.hidden", Buffer.from("Fictional dotfile.\r\n")],
  [".gitignore", Buffer.from("fictional-output/\n")],
  ["other/unselected.txt", Buffer.from("Never staged.")],
  ["link", Buffer.from("selected/binary.dat")],
]);
const modes: Readonly<Record<string, SourceTreeEntry["mode"]>> = { "selected/nested/run.sh": "100755", link: "120000" };

let repository: ReturnType<typeof sourceVersionRepository> | null = null;

function fixture() {
  const { version, entries, bodies } = repository ??= sourceVersionRepository(
    [...files].map(([file, body]) => [file, modes[file] ?? "100644", body] as const),
    ["selected"],
    (git) => git(["update-index", "--add", "--cacheinfo", `160000,${"a".repeat(40)},submodule`]),
  );
  const served = fixtureSourceReader({}, { repository }, 2);
  const treeRead = vi.fn((input: string, offset: number, signal: AbortSignal) => served.tree(input, offset, signal));
  const blobRead = vi.fn((input: string, blob: string, signal: AbortSignal) => served.blob(input, blob, signal));
  const reader: SourceInputReader = { ...served, tree: treeRead, blob: blobRead };
  const data = temporaryDirectory("source-version-runs");
  const cache = new SourceInputCache(path.join(data, "cache"), 1024 * 1024);
  let run = 0;
  const folder = () => prepareRunFolder(data, String(++run), { toolFileName: "fixture.mjs", toolFileSuffix: ".mjs", toolSource: "", supportFiles: [] });
  const stage = (descriptor: FrozenSourceVersion = version, read: SourceInputReader | null = reader, limit = 1024 * 1024) => {
    const runFolder = folder();
    return { runFolder, result: stageSourceVersions(runFolder, { repository: { ...descriptor } }, read, cache, new AbortController().signal, limit) };
  };
  return { version, entries, bodies, files, reader, treeRead, blobRead, stage, cache, data };
}

const available = gitIsInstalled();
if (!available) process.stderr.write("Skipping real source version staging tests: git is not on PATH.\n");

describe.skipIf(!available)("frozen source version staging", () => {
  it("stages exact selected bytes, includes dotfiles, and reuses verified cached blobs", async () => {
    const source = fixture();
    const first = source.stage();
    const staged = await first.result;
    const directory = path.join(first.runFolder.inputDirectory, "repository", "files");
    expect(staged).toEqual({ repository: { format: "dmw-local-source-version/1", directory, source: source.version.source, commit: source.version.commit, paths: ["selected"], file_count: 3 } });
    for (const [file, bytes] of source.files) {
      if (file.startsWith("selected/")) expect(fs.readFileSync(path.join(directory, file))).toEqual(bytes);
      else expect(fs.existsSync(path.join(directory, file))).toBe(false);
    }
    expect(fs.existsSync(path.join(directory, "submodule"))).toBe(false);
    expect(source.treeRead).toHaveBeenCalledTimes(4);
    expect(source.blobRead).toHaveBeenCalledTimes(3);
    await source.stage().result;
    expect(source.blobRead).toHaveBeenCalledTimes(3);
    const selected = source.entries.find((entry) => entry.path === "selected/binary.dat");
    if (selected === undefined) throw new Error("Missing fictional binary.");
    fs.writeFileSync(path.join(source.data, "cache", `blob-${selected.blob}`), Buffer.alloc(selected.size));
    await source.stage().result;
    expect(source.blobRead).toHaveBeenCalledTimes(4);
  });

  it("refuses a tampered blob before writing it", async () => {
    const source = fixture();
    const run = source.stage(source.version, { ...source.reader, blob: () => Promise.resolve(Buffer.from("tampered")) });
    await expect(run.result).rejects.toThrow(/blob/);
    expect(fs.readdirSync(path.join(run.runFolder.inputDirectory, "repository", "files", "selected"))).toEqual([]);
  });

  it.each(["digest", "tree", "commit", "path", "order", "mode", "paging", "count", "selected_bytes"] as const)("refuses an invalid %s before any blob read", async (failure) => {
    const source = fixture();
    let version = source.version;
    if (failure === "digest") version = { ...version, listing_digest: `sha256:${"0".repeat(64)}` };
    if (failure === "tree") version = { ...version, tree: "0".repeat(40) };
    if (failure === "commit") version = { ...version, commit_object: Buffer.from("tampered commit").toString("base64") };
    if (failure === "count") version = { ...version, selected_count: 2 };
    if (failure === "selected_bytes") version = { ...version, selected_bytes: version.selected_bytes + 1 };
    const reader: SourceInputReader = { ...source.reader, tree: async (...args) => {
      const page = await source.reader.tree(...args);
      if (page.offset !== 0) return page;
      if (failure === "paging") return { ...page, next_offset: 0 };
      const entries = [...page.entries];
      if (failure === "order") entries.reverse();
      if (failure === "path" || failure === "mode") entries[0] = { ...entries[0] as SourceTreeEntry, ...(failure === "path" ? { path: "../escape" } : { mode: "040000" as SourceTreeEntry["mode"] }) };
      return { ...page, entries };
    } };
    const run = source.stage(version, reader);
    await expect(run.result).rejects.toThrow();
    expect(source.blobRead).not.toHaveBeenCalled();
    expect(fs.readdirSync(run.runFolder.inputDirectory)).toEqual([]);
  });

  it.each(["link", "submodule", ""])("refuses a selection covering a symlink or gitlink: %s", async (selection) => {
    const source = fixture();
    await expect(source.stage({ ...source.version, paths: selection === "" ? [] : [selection] }).result).rejects.toThrow(/regular files/);
    expect(source.blobRead).not.toHaveBeenCalled();
  });

  it("checks the byte bound and descriptor before any read", async () => {
    const source = fixture();
    await expect(source.stage(source.version, source.reader, source.version.selected_bytes - 1).result).rejects.toThrow(/bound/);
    await expect(source.stage({ ...source.version, paths: ["../escape"] }).result).rejects.toThrow(/descriptor/);
    await expect(source.stage(source.version, null).result).rejects.toThrow(/authenticated/);
    expect(source.treeRead).not.toHaveBeenCalled();
  });

  it("passes only the local source version to a real tool run", async () => {
    const source = fixture();
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: source.data, runtimes: [new NodeToolRuntime()], stderrLogBytes: 1024, logger: silentLogger });
    const specification: ToolRunSpecification = {
      runId: "0192f0d0-7777-7000-8000-000000000001", runtime: "node",
      tool: { name: "fixture", reference: source.version.source, fileName: "fixture.mjs", source: `import fs from "node:fs"; import {readRequest, writeResult} from "./dmw-tool-sdk.mjs"; const input = readRequest().inputs.repository; writeResult({report: {format: input.format, file_count: input.file_count, entries: fs.readdirSync(input.directory), keys: Object.keys(input).sort()}});` },
      parameters: {}, inputs: { repository: { ...source.version } }, model: null,
      workspaceFiles: {}, workspaceRoot: null, maximumWorkspaceFileBytes: 1024 * 1024,
      limits: { timeoutMilliseconds: 60_000, memoryMegabytes: 64, maximumOutputBytes: 1024 * 1024, maximumResultBytes: 64 * 1024 }, workspace: null, uploads: {},
    };
    const result = await runner.run(specification, new AbortController().signal, null, source.reader);
    expect(result.outcome).toEqual({ kind: "completed", outputs: { report: { format: "dmw-local-source-version/1", file_count: 3, entries: ["selected"], keys: ["commit", "directory", "file_count", "format", "paths", "source"] } } });
  });

  it.skipIf(process.platform !== "win32").each(["CON.txt", "trailing.", "trailing ", "case/File", "case/file"])("refuses unsafe selected Windows paths: %s", async (unsafe) => {
    const source = fixture();
    const entries = source.entries.map((entry) => entry.path === "selected/binary.dat" ? { ...entry, path: `selected/${unsafe}` } : entry);
    if (unsafe.startsWith("case/")) entries.push({ ...entries.find((entry) => entry.path === `selected/${unsafe}`) as SourceTreeEntry, path: `selected/${unsafe === "case/File" ? "case/file" : "case/File"}` });
    entries.sort((a, b) => Buffer.compare(Buffer.from(a.path), Buffer.from(b.path)));
    const tree = gitTreeId(entries, 40);
    const body = Buffer.from(`tree ${tree}\n\nFictional commit.\n`);
    const commit = createHash("sha1").update(`commit ${String(body.length)}\0`).update(body).digest("hex");
    const version = { ...source.version, tree, commit, source: `fictional@${commit}`, commit_object: body.toString("base64"), entry_count: entries.length, listing_digest: listingDigestOf(entries) };
    const run = source.stage(version, { ...source.reader, tree: () => Promise.resolve({ source: version.source, entry_count: entries.length, offset: 0, next_offset: null, entries }) });
    await expect(run.result).rejects.toThrow(/Windows/);
  });
});

describe("source version descriptor validation", () => {
  it.each([".github/workflows/check.yml", ".gitignore", "space name/Äon.txt"])("accepts plain listing paths: %s", (file) => { expect(plainSourcePath(file)).toBe(true); });
  it.each(["", ".", "..", "a/../b", "a//b", "/a", "C:/a", "a\\b", "a\0b", "a\nb", "ä".repeat(128)])("refuses unsafe listing paths: %s", (file) => { expect(plainSourcePath(file)).toBe(false); });
  it("ignores other formats", () => { expect(frozenSourceVersion({ format: "other" })).toBeNull(); });
  it.each([{ commit: "A".repeat(40) }, { tree: "b".repeat(64) }, { commit_object: "***" }, { selected_bytes: -1 }, { selected_count: 0.5 }, { entry_count: Number.MAX_SAFE_INTEGER + 1 }, { paths: ["a\\b"] }, { listing_digest: "sha256:bad" }, { source: "wrong@commit" }, { extra: true }])("rejects malformed descriptors: %j", (change) => {
    const value: JsonValue = { format: "dmw-source-version/1", source: `fictional@${"a".repeat(40)}`, commit: "a".repeat(40), tree: "b".repeat(40), commit_object: Buffer.from("fictional").toString("base64"), paths: [], entry_count: 1, selected_count: 1, selected_bytes: 1, listing_digest: `sha256:${"c".repeat(64)}`, ...change };
    expect(() => frozenSourceVersion(value)).toThrow(/descriptor/);
  });
});

describe("source version HTTP reads", () => {
  it("uses turn authentication, listing-sized blob bounds, and a shared timeout", async () => {
    const requests: { url: string | undefined; authorization: string | undefined }[] = [];
    const blob = "a".repeat(40);
    let oversized = false;
    const server = http.createServer((request, response) => {
      requests.push({ url: request.url, authorization: request.headers.authorization });
      if (request.url?.includes("/slow/")) { /* The reader's timeout ends this response. */ }
      else if (request.url?.includes("/tree?")) response.end(JSON.stringify({ source: "fictional", entry_count: 1, offset: 0, next_offset: null, entries: [{ path: ".gitignore", mode: "100644", blob, size: 3 }] }));
      else response.end(Buffer.from(oversized ? [0, 255, 13, 10] : [0, 255, 13]));
    });
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    const url = `http://127.0.0.1:${String((server.address() as AddressInfo).port)}/inputs`;
    try {
      const reader = httpSourceInputReader({ url, token: "fictional-read-token" }, 5000);
      const signal = new AbortController().signal;
      await expect(reader.blob("repository", blob, signal)).rejects.toThrow(/listed size/);
      await reader.tree("repository", 0, signal);
      expect(await reader.blob("repository", blob, signal)).toEqual(Buffer.from([0, 255, 13]));
      oversized = true;
      await expect(reader.blob("repository", blob, signal)).rejects.toThrow(/byte bound/);
      expect(requests).toEqual([
        { url: "/inputs/repository/tree?offset=0&limit=2000", authorization: "Bearer fictional-read-token" },
        { url: `/inputs/repository/blobs/${blob}`, authorization: "Bearer fictional-read-token" },
        { url: `/inputs/repository/blobs/${blob}`, authorization: "Bearer fictional-read-token" },
      ]);
      const slow = httpSourceInputReader({ url, token: "fictional-read-token" }, 30);
      await expect(slow.tree("slow", 0, signal)).rejects.toThrow();
    } finally {
      server.closeAllConnections();
      await new Promise<void>((resolve) => server.close(() => { resolve(); }));
    }
  });
});
