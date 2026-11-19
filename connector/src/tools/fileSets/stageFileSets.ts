import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { canonicalJsonText } from "../../protocol/canonicalJson.js";
import type { StagedFileSet } from "../../protocol/generated/runFile.js";
import type { FileSetReference } from "../../protocol/generated/serverToConnector.js";
import type { FileCache } from "./fileCache.js";
import { cacheKeyOf, matchesFileDigest, parsedFileDigest, type FileDigest } from "./fileDigest.js";
import { FileSetPaths } from "./filePaths.js";
import { fileContentsPageBytes, fileContentsPageFiles, FileSetStagingRefused, fileSetPageEntries, type FileSetEntry, type FileSetReader } from "./fileSetReader.js";

/**
 * What one run may stage on this PC, together over all its file sets: the PC owner's
 * `limits.maximum_staged_input_megabytes` and `limits.maximum_staged_input_files`. Every file
 * and folder is also charged a fixed allocation, and the listing its own bytes, so a set of
 * many empty files or large labels is refused before its contents are read (attack A-19).
 */
export interface StagingBudget {
  readonly maximumBytes: number;
  readonly maximumFiles: number;
}

/** What a file or folder costs the budget besides its bytes: one file system allocation unit. */
export const allocationChargeBytes = 4096;
const maximumLabelBytes = 4 * 1024;
const inputNamePattern = /^[a-z][a-z0-9_]{0,62}$/;

/** Where a run's file sets go: one folder per input, and the checked listings beside them. */
export interface StagingFolders {
  readonly inputDirectory: string;
  readonly listingDirectory: string;
}

interface ListedFile {
  readonly path: string;
  readonly digest: FileDigest;
  readonly size: number;
  readonly file: string;
}

/**
 * Stages each file set the turn names, as the turn names it and nothing else (design I-1):
 * the listing is read in pages and checked (order, places, count, size, digest) before any
 * content is read, and every file is checked against its digest before it is written, with
 * exclusive create, under its input's folder. The checked listing goes to `listings/`, out of
 * the files' reach (A-20). Throws for anything that differs from the turn; the caller removes
 * the run folder.
 */
export async function stageFileSets(
  folders: StagingFolders,
  fileSets: Readonly<Record<string, FileSetReference | undefined>>,
  reader: FileSetReader | null,
  cache: FileCache,
  budget: StagingBudget,
  signal: AbortSignal,
): Promise<Readonly<Record<string, StagedFileSet>>> {
  const named = Object.entries(fileSets)
    .flatMap(([name, reference]) => (reference === undefined ? [] : [{ name, reference }]))
    .sort((left, right) => (left.name < right.name ? -1 : 1));
  if (named.length === 0) return {};
  if (reader === null) throw new FileSetStagingRefused("A file set needs an authenticated turn read.");
  const spent = { bytes: 0, files: 0 };
  const charge = (bytes: number, files: number): void => {
    spent.bytes += bytes;
    spent.files += files;
    if (spent.bytes > budget.maximumBytes || spent.files > budget.maximumFiles) throw new FileSetStagingRefused("The tool's inputs are larger than this PC lets a run stage.");
  };
  const staged: Record<string, StagedFileSet> = {};
  for (const { name, reference } of named) {
    if (!inputNamePattern.test(name)) throw new FileSetStagingRefused("Invalid file set input name.");
    const folder = path.join(folders.inputDirectory, name);
    const listing = path.join(folders.listingDirectory, `${name}.jsonl`);
    fs.mkdirSync(folder);
    const files = await stageListing(name, reference, reader, folder, listing, charge, signal);
    await stageContents(name, files, reader, cache, signal);
    staged[name] = { folder, listing, file_count: files.length };
  }
  return staged;
}

async function stageListing(
  name: string,
  reference: FileSetReference,
  reader: FileSetReader,
  folder: string,
  listing: string,
  charge: (bytes: number, files: number) => void,
  signal: AbortSignal,
): Promise<ListedFile[]> {
  const digest = createHash("sha256");
  const places = new FileSetPaths();
  const files: ListedFile[] = [];
  let previous: Buffer | null = null;
  let total = 0;
  const output = fs.openSync(listing, "wx");
  try {
    for (let offset = 0; ; ) {
      signal.throwIfAborted();
      const page = await reader.page(name, offset, signal);
      if (page.digest !== reference.digest || page.file_count !== reference.file_count || page.offset !== offset ||
          page.entries.length > fileSetPageEntries || page.entries.length > reference.file_count - offset) {
        throw new FileSetStagingRefused("A file set listing page differs from the turn.");
      }
      for (const entry of page.entries) {
        const canonical = canonicalEntry(entry);
        const line = canonicalJsonText(canonical);
        const parsed = parsedFileDigest(entry.digest);
        const current = Buffer.from(entry.path, "utf8");
        if (parsed === null || !Number.isSafeInteger(entry.size_bytes) || entry.size_bytes < 0 ||
            (canonical.label !== undefined && Buffer.byteLength(canonicalJsonText(canonical.label), "utf8") > maximumLabelBytes) ||
            (previous !== null && Buffer.compare(previous, current) >= 0)) {
          throw new FileSetStagingRefused("A file set listing entry is invalid or out of order.");
        }
        previous = current;
        const newFolders = places.add(entry.path);
        // The line kept, the file and each folder it opens, then its bytes (A-19).
        charge(Buffer.byteLength(line, "utf8") + allocationChargeBytes * (1 + newFolders) + entry.size_bytes, 1);
        digest.update(`${line}\n`, "utf8");
        total += entry.size_bytes;
        const file = path.join(folder, ...entry.path.split("/"));
        fs.writeSync(output, `${JSON.stringify({ ...canonical, file })}\n`);
        files.push({ path: entry.path, digest: parsed, size: entry.size_bytes, file });
      }
      offset += page.entries.length;
      const next = offset < reference.file_count ? offset : null;
      if (page.next_offset !== next || (page.entries.length === 0 && next !== null)) throw new FileSetStagingRefused("A file set listing made no progress.");
      if (next === null) break;
    }
  } finally {
    fs.closeSync(output);
  }
  if (files.length !== reference.file_count || total !== reference.total_bytes || `sha256:${digest.digest("hex")}` !== reference.digest) {
    throw new FileSetStagingRefused("A file set listing does not match its digest, count and size.");
  }
  return files;
}

/** The entry as the server hashed it: these fields and no others, `label` only when present. */
function canonicalEntry(entry: FileSetEntry): FileSetEntry {
  return {
    path: entry.path,
    digest: entry.digest,
    size_bytes: entry.size_bytes,
    ...(entry.label === undefined || entry.label === null ? {} : { label: entry.label }),
  };
}

async function stageContents(name: string, files: readonly ListedFile[], reader: FileSetReader, cache: FileCache, signal: AbortSignal): Promise<void> {
  const missing: ListedFile[] = [];
  // Files with the same bytes as one fetched in this run: fetched once, copied here.
  const copies: (readonly [ListedFile, ListedFile])[] = [];
  const fetchedFirst = new Map<string, ListedFile>();
  for (const file of files) {
    signal.throwIfAborted();
    fs.mkdirSync(path.dirname(file.file), { recursive: true });
    const key = cacheKeyOf(file.digest);
    if (cache.copy(key, file.file) && verified(file)) continue;
    cache.remove(key);
    fs.rmSync(file.file, { force: true });
    const first = fetchedFirst.get(key);
    if (first === undefined) {
      fetchedFirst.set(key, file);
      missing.push(file);
    } else {
      copies.push([file, first]);
    }
  }
  for (let start = 0; start < missing.length; ) {
    signal.throwIfAborted();
    const first = missing[start];
    if (first === undefined) break;
    if (first.size > fileContentsPageBytes) {
      write(first, await reader.content(name, first.path, first.size, signal), cache);
      start += 1;
      continue;
    }
    const batch: ListedFile[] = [];
    let bytes = 0;
    for (const file of missing.slice(start, start + fileContentsPageFiles)) {
      if (file.size > fileContentsPageBytes || (batch.length > 0 && bytes + file.size > fileContentsPageBytes)) break;
      batch.push(file);
      bytes += file.size;
    }
    const page = await reader.contents(name, batch.map((file) => file.path), signal);
    if (page.files.length === 0 || page.files.length > batch.length) throw new FileSetStagingRefused("A file set contents page made no progress.");
    for (const [index, content] of page.files.entries()) {
      // In the order asked: the n-th file of the page is the n-th file asked for.
      const file = batch[index];
      if (file === undefined || file.path !== content.path) throw new FileSetStagingRefused("A file set contents page holds a file not asked for.");
      write(file, Buffer.from(content.base64, "base64"), cache);
    }
    start += page.files.length;
  }
  for (const [file, first] of copies) {
    fs.copyFileSync(first.file, file.file, fs.constants.COPYFILE_EXCL);
    if (!verified(file)) throw new FileSetStagingRefused("A staged file differs from its listed size and digest.");
  }
}

function write(file: ListedFile, bytes: Buffer, cache: FileCache): void {
  if (bytes.length !== file.size || !matchesFileDigest(bytes, file.digest)) throw new FileSetStagingRefused("A staged file differs from its listed size and digest.");
  fs.writeFileSync(file.file, bytes, { flag: "wx" });
  cache.put(cacheKeyOf(file.digest), file.file);
}

function verified(file: ListedFile): boolean {
  const bytes = fs.readFileSync(file.file);
  return bytes.length === file.size && matchesFileDigest(bytes, file.digest);
}
