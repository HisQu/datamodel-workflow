/**
 * Spec: the tool-agnostic connector's design (§3.2, invariants I-1, I-4, I-5): the connector
 * stages a file set exactly as the turn names it and nothing else. It checks the listing against
 * the turn's digest, count and size before any content is read, every file against its digest
 * before it is written, keeps the listing out of the files' reach, refuses what would leave the
 * input's folder or alias another file on this file system, and stays within the PC owner's
 * staging budget. Attacks A-3 to A-7, A-19 and A-20 of its attack list.
 */
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { canonicalJsonText } from "../../src/protocol/canonicalJson.js";
import { FileCache } from "../../src/tools/fileSets/fileCache.js";
import { FileSetPaths, plainFileSetPath } from "../../src/tools/fileSets/filePaths.js";
import { FileSetStagingRefused, type FileSetReader } from "../../src/tools/fileSets/fileSetReader.js";
import { allocationChargeBytes, stageFileSets, type StagingBudget } from "../../src/tools/fileSets/stageFileSets.js";
import { gitBlobIdOfBytes } from "../../src/tools/gitBlobId.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { fixtureFileSet, fixtureFileSetReader, type FixtureFile, type FixtureFileSet } from "../support/fileSetFixtures.js";

const roomy: StagingBudget = { maximumBytes: 64 * 1024 * 1024, maximumFiles: 10_000 };

function folders() {
  const root = temporaryDirectory("file-sets");
  const inputDirectory = path.join(root, "inputs");
  const listingDirectory = path.join(root, "listings");
  fs.mkdirSync(inputDirectory);
  fs.mkdirSync(listingDirectory);
  return { root, inputDirectory, listingDirectory };
}

function cache(): FileCache {
  return new FileCache(temporaryDirectory("file-cache"), 16 * 1024 * 1024);
}

const text = (body: string): Buffer => Buffer.from(body, "utf8");

async function stage(sets: Readonly<Record<string, FixtureFileSet>>, reader: FileSetReader = fixtureFileSetReader(sets), budget = roomy, fileCache = cache()) {
  const where = folders();
  const staged = await stageFileSets(where, Object.fromEntries(Object.entries(sets).map(([name, set]) => [name, set.reference])), reader, fileCache, budget, new AbortController().signal);
  return { where, staged };
}

/** A reader that answers like `honest` but with its answers changed by `change`, as a lying server would. */
function lying(honest: FileSetReader, change: Partial<FileSetReader>): FileSetReader {
  return { ...honest, ...change };
}

describe("staging file sets", () => {
  it("writes each file at its path under its input's folder, and the checked listing beside, under listings/", async () => {
    const units = fixtureFileSet([
      { path: "units/00000000", bytes: text("Erster Eintrag."), label: { unit: "u1", kind: "document" } },
      { path: "units/00000001", bytes: text("Zweiter Eintrag."), label: { unit: "u2", kind: "document" } },
    ]);
    const { where, staged } = await stage({ source: units });
    const folder = path.join(where.inputDirectory, "source");
    expect(staged).toEqual({ source: { folder, listing: path.join(where.listingDirectory, "source.jsonl"), file_count: 2 } });
    expect(fs.readFileSync(path.join(folder, "units", "00000001"), "utf8")).toBe("Zweiter Eintrag.");
    const lines = fs.readFileSync(path.join(where.listingDirectory, "source.jsonl"), "utf8").trim().split("\n").map((line) => JSON.parse(line) as Record<string, unknown>);
    expect(lines).toEqual(units.entries.map((entry) => ({ ...entry, file: path.join(folder, ...entry.path.split("/")) })));
    expect(fs.readdirSync(folder)).toEqual(["units"]);
  });

  it("checks files a frozen source version names by their Git blob ID", async () => {
    const body = text("# Fictional source\n");
    const set = fixtureFileSet([{ path: "files/README.md", bytes: body, digest: `git-blob-sha1:${gitBlobIdOfBytes(body, 40)}` }]);
    const { where } = await stage({ version: set });
    expect(fs.readFileSync(path.join(where.inputDirectory, "version", "files", "README.md"))).toEqual(body);
    const wrong = fixtureFileSet([{ path: "files/README.md", bytes: body, digest: `git-blob-sha1:${"0".repeat(40)}` }]);
    await expect(stage({ version: wrong })).rejects.toThrow(/differs from its listed size and digest/);
  });

  it("reads a file larger than a contents page on its own", async () => {
    const large = Buffer.alloc(5 * 1024 * 1024, 7);
    const set = fixtureFileSet([{ path: "large.bin", bytes: large }, { path: "small.txt", bytes: text("klein") }]);
    const reader = fixtureFileSetReader({ big: set });
    const { where } = await stage({ big: set }, reader);
    expect(fs.statSync(path.join(where.inputDirectory, "big", "large.bin")).size).toBe(large.length);
    expect(reader.reads).toContain("content big large.bin");
  });

  it("pages a long listing and fetches each distinct file once, the PC cache keeping it for the next run", async () => {
    const files: FixtureFile[] = Array.from({ length: 300 }, (_unused, index) => ({ path: `units/${String(index).padStart(8, "0")}`, bytes: text(index % 2 === 0 ? "Gleicher Text." : `Text ${String(index)}`) }));
    const set = fixtureFileSet(files);
    const fileCache = cache();
    const first = fixtureFileSetReader({ source: set }, 100);
    await stage({ source: set }, first, roomy, fileCache);
    expect(first.reads.filter((read) => read.startsWith("page"))).toEqual(["page source 0", "page source 100", "page source 200"]);
    const fetched = first.reads.filter((read) => read.startsWith("contents")).reduce((total, read) => total + Number(read.split(" ")[2]), 0);
    expect(fetched).toBe(151);
    const second = fixtureFileSetReader({ source: set }, 100);
    const { where } = await stage({ source: set }, second, roomy, fileCache);
    expect(second.reads.filter((read) => !read.startsWith("page"))).toEqual([]);
    expect(fs.readFileSync(path.join(where.inputDirectory, "source", "units", "00000299"), "utf8")).toBe("Text 299");
  });

  it("re-checks a cached file before using it and fetches it again when it changed (A-7)", async () => {
    const set = fixtureFileSet([{ path: "a.txt", bytes: text("Original.") }]);
    const directory = temporaryDirectory("file-cache");
    await stage({ source: set }, fixtureFileSetReader({ source: set }), roomy, new FileCache(directory, 1024 * 1024));
    const [cached] = fs.readdirSync(directory);
    fs.writeFileSync(path.join(directory, cached ?? ""), "Changed!!");
    const reader = fixtureFileSetReader({ source: set });
    const { where } = await stage({ source: set }, reader, roomy, new FileCache(directory, 1024 * 1024));
    expect(fs.readFileSync(path.join(where.inputDirectory, "source", "a.txt"), "utf8")).toBe("Original.");
    expect(reader.reads).toContain("contents source 1");
  });

  it.each([
    ["a digest the listing does not add up to", (set: FixtureFileSet) => ({ ...set, reference: { ...set.reference, digest: `sha256:${"0".repeat(64)}` } })],
    ["a count the listing does not have", (set: FixtureFileSet) => ({ ...set, reference: { ...set.reference, file_count: set.reference.file_count + 1 } })],
    ["a size the files do not add up to", (set: FixtureFileSet) => ({ ...set, reference: { ...set.reference, total_bytes: set.reference.total_bytes + 1 } })],
  ])("refuses a listing that differs from the turn: %s (A-4)", async (_case, change) => {
    const set = fixtureFileSet([{ path: "a.txt", bytes: text("A.") }, { path: "b.txt", bytes: text("B.") }]);
    const changed = change(set);
    const where = folders();
    await expect(stageFileSets(where, { source: changed.reference }, fixtureFileSetReader({ source: set }), cache(), roomy, new AbortController().signal)).rejects.toThrow(/listing/);
  });

  it("refuses entries that do not hash to the turn's digest, even when every page claims that digest (A-4)", async () => {
    const set = fixtureFileSet([{ path: "a.txt", bytes: text("A.") }, { path: "b.txt", bytes: text("B.") }]);
    const claimed = { ...set.reference, digest: `sha256:${"0".repeat(64)}` };
    const echoing = lying(fixtureFileSetReader({ source: set }), {
      page: (_input, offset) => Promise.resolve({ digest: claimed.digest, file_count: claimed.file_count, offset, next_offset: null, entries: [...set.entries] }),
    });
    const reads: string[] = [];
    const counting = lying(echoing, { contents: (input, paths, signal) => { reads.push("contents"); return echoing.contents(input, paths, signal); } });
    await expect(stageFileSets(folders(), { source: claimed }, counting, cache(), roomy, new AbortController().signal)).rejects.toThrow(/does not match its digest/);
    expect(reads).toEqual([]);
  });

  it.each([
    ["unsorted paths", ["b.txt", "a.txt"]],
    ["a path twice", ["a.txt", "a.txt"]],
  ])("refuses a listing with %s (A-4)", async (_case, paths) => {
    const set = fixtureFileSet(paths.map((file) => ({ path: file, bytes: text(file) })));
    const unsorted = { ...set, entries: paths.map((file) => set.entries.find((entry) => entry.path === file) ?? set.entries[0]).filter((entry) => entry !== undefined) };
    const digest = createHash("sha256");
    for (const entry of unsorted.entries) digest.update(`${canonicalJsonText(entry)}\n`);
    const reference = { ...set.reference, digest: `sha256:${digest.digest("hex")}`, file_count: unsorted.entries.length };
    const reader = lying(fixtureFileSetReader({ source: set }), {
      page: (_input, offset) => Promise.resolve({ digest: reference.digest, file_count: reference.file_count, offset, next_offset: null, entries: [...unsorted.entries] }),
    });
    await expect(stageFileSets(folders(), { source: reference }, reader, cache(), roomy, new AbortController().signal)).rejects.toThrow(/out of order|one place twice/);
  });

  it("refuses a page that makes no progress, and contents not asked for (A-4, A-5)", async () => {
    const set = fixtureFileSet([{ path: "a.txt", bytes: text("A.") }, { path: "b.txt", bytes: text("B.") }]);
    const honest = fixtureFileSetReader({ source: set });
    const stalled = lying(honest, { page: (_input, offset) => Promise.resolve({ digest: set.reference.digest, file_count: 2, offset, next_offset: offset, entries: [] }) });
    await expect(stage({ source: set }, stalled)).rejects.toThrow(/no progress/);
    const swapped = lying(honest, { contents: () => Promise.resolve({ files: [{ path: "b.txt", base64: text("B.").toString("base64") }] }) });
    await expect(stage({ source: set }, swapped)).rejects.toThrow(/not asked for/);
    const changed = lying(honest, { contents: (_input, paths) => Promise.resolve({ files: paths.map((file) => ({ path: file, base64: text("Other bytes.").toString("base64") })) }) });
    await expect(stage({ source: set }, changed)).rejects.toThrow(/differs from its listed size and digest/);
  });

  it("refuses inputs larger than the PC owner lets a run stage, before any content is read (A-6, A-19)", async () => {
    const bulky = fixtureFileSet([{ path: "a.bin", bytes: Buffer.alloc(4096) }]);
    const reader = fixtureFileSetReader({ source: bulky });
    await expect(stage({ source: bulky }, reader, { maximumBytes: 4096, maximumFiles: 10 })).rejects.toThrow(/larger than this PC lets a run stage/);
    expect(reader.reads.some((read) => read.startsWith("content"))).toBe(false);
    // Many empty files cost their allocation: a million would never pass a small budget.
    const empty = fixtureFileSet(Array.from({ length: 50 }, (_unused, index) => ({ path: `e/${String(index)}`, bytes: Buffer.alloc(0) })));
    await expect(stage({ source: empty }, fixtureFileSetReader({ source: empty }), { maximumBytes: 40 * allocationChargeBytes, maximumFiles: 1000 })).rejects.toThrow(/larger than this PC lets a run stage/);
    await expect(stage({ source: empty }, fixtureFileSetReader({ source: empty }), { maximumBytes: 64 * 1024 * 1024, maximumFiles: 49 })).rejects.toThrow(/larger than this PC lets a run stage/);
  });

  it("keeps payload and the connector's listing apart: a file named listing.jsonl stays a file of its input (A-20)", async () => {
    const set = fixtureFileSet([{ path: "listing.jsonl", bytes: text("not the connector's") }]);
    const { where } = await stage({ source: set });
    expect(fs.readFileSync(path.join(where.inputDirectory, "source", "listing.jsonl"), "utf8")).toBe("not the connector's");
    expect(JSON.parse(fs.readFileSync(path.join(where.listingDirectory, "source.jsonl"), "utf8").trim())).toMatchObject({ path: "listing.jsonl" });
  });
});

describe("file set paths (A-3)", () => {
  it.each([
    "", "..", "../x", "a/../b", "/abs", "a//b", "./a", "a\\b", "C:x", "a:stream", "a\u0000b", "a\u001fb", "x".repeat(256), Array.from({ length: 33 }, () => "a").join("/"),
  ])("refuses %j everywhere", (candidate) => {
    expect(plainFileSetPath(candidate, false)).toBe(false);
    expect(plainFileSetPath(candidate, true)).toBe(false);
  });

  it.each(["CON", "con.txt", "a/NUL", "COM1.log", "LPT9", "trailing.", "trailing ", "a<b", "a|b", "a?b", "a*b", 'a"b'])("refuses %j on Windows only", (candidate) => {
    expect(plainFileSetPath(candidate, true)).toBe(false);
    expect(plainFileSetPath(candidate, false)).toBe(true);
  });

  it("refuses two paths that are one place on Windows, and a file where another needs a folder", () => {
    const windows = new FileSetPaths(true);
    windows.add("Files/Readme.md");
    expect(() => { windows.add("files/README.md"); }).toThrow(/one place twice/);
    const posix = new FileSetPaths(false);
    posix.add("Files/Readme.md");
    posix.add("files/README.md");
    const nested = new FileSetPaths(false);
    nested.add("a");
    expect(() => { nested.add("a/b"); }).toThrow(/file where another needs a folder/);
    const reverse = new FileSetPaths(false);
    reverse.add("a/b");
    expect(() => { reverse.add("a"); }).toThrow(/one place twice/);
    // Spec: D-4 of the connector-setup draft (15 Nov 09:41): a path refusal is the stager's own, in DMW's words, so
    // it reaches the Run as such instead of the generic staging sentence.
    // refuses a bad path with a staging refusal the Run may be told.
    {
      const refusals = [
        () => { new FileSetPaths(false).add("../outside"); },
        () => { const twice = new FileSetPaths(false); twice.add("a"); twice.add("a"); },
        () => { const nested = new FileSetPaths(false); nested.add("a"); nested.add("a/b"); },
      ];
      for (const refusal of refusals) expect(refusal).toThrow(FileSetStagingRefused);
    }
  });
});
