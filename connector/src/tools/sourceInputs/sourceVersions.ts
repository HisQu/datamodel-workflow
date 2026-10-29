import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { canonicalJsonText } from "../../protocol/canonicalJson.js";
import type { RunFolder } from "../runFolder.js";
import type { JsonValue } from "../toolRunTypes.js";
import type { SourceInputCache } from "./cache.js";
import { gitBlobIdOfBytes, gitTreeId, verifyGitCommit } from "./gitTree.js";
import { checkedSourceTreeEntry, frozenSourceVersion, sourceTreePageEntries, type FrozenSourceVersion, type SourceInputReader, type SourceTreeEntry } from "./types.js";

/** Verify a whole committed tree before copying only the selected regular files. */
export async function stageSourceVersions(folder: RunFolder, inputs: Readonly<Record<string, JsonValue>>, reader: SourceInputReader | null, cache: SourceInputCache, signal: AbortSignal, maximumSelectedBytes: number): Promise<Readonly<Record<string, JsonValue>>> {
  const staged: Record<string, JsonValue> = {};
  for (const [name, value] of Object.entries(inputs)) {
    const version = frozenSourceVersion(value);
    if (version === null) continue;
    signal.throwIfAborted();
    if (!Number.isSafeInteger(maximumSelectedBytes) || maximumSelectedBytes < 0 || version.selected_bytes > maximumSelectedBytes) throw new Error("Source version exceeds its selected byte bound.");
    if (reader === null) throw new Error("A frozen source version needs an authenticated turn read.");
    if (!/^[a-z][a-z0-9_]{0,62}$/.test(name)) throw new Error("Invalid source input name.");
    const entries = await readTree(name, version, reader, signal);
    const hexDigits = version.commit.length === 40 ? 40 : 64;
    if (gitTreeId(entries, hexDigits) !== version.tree) throw new Error("Source tree differs from its frozen tree ID.");
    verifyGitCommit(version.commit, version.tree, Buffer.from(version.commit_object, "base64"));
    const selected = selectedEntries(entries, version);
    const directory = path.resolve(folder.inputDirectory, name, "files");
    fs.mkdirSync(directory, { recursive: true });
    let writtenBytes = 0;
    for (const entry of selected) {
      signal.throwIfAborted();
      const file = path.join(directory, ...entry.path.split("/"));
      fs.mkdirSync(path.dirname(file), { recursive: true });
      const key = `blob-${entry.blob}`;
      let bytes: Buffer | null = cache.copy(key, file) ? fs.readFileSync(file) : null;
      if (bytes === null || bytes.length !== entry.size || gitBlobIdOfBytes(bytes, hexDigits) !== entry.blob) {
        cache.remove(key);
        fs.rmSync(file, { force: true });
        bytes = await reader.blob(name, entry.blob, signal);
        if (bytes.length !== entry.size || gitBlobIdOfBytes(bytes, hexDigits) !== entry.blob) throw new Error("Source blob differs from its frozen size and ID.");
        fs.writeFileSync(file, bytes, { flag: "wx" });
        cache.put(key, file);
      }
      fs.chmodSync(file, entry.mode === "100755" ? 0o755 : 0o644);
      writtenBytes += bytes.length;
    }
    if (writtenBytes !== version.selected_bytes) throw new Error("Source version written bytes differ from its frozen selection.");
    staged[name] = { format: "dmw-local-source-version/1", directory, source: version.source, commit: version.commit, paths: [...version.paths], file_count: version.selected_count };
  }
  return staged;
}

async function readTree(name: string, version: FrozenSourceVersion, reader: SourceInputReader, signal: AbortSignal): Promise<SourceTreeEntry[]> {
  const entries: SourceTreeEntry[] = [];
  let previous: Buffer | null = null;
  for (;;) {
    signal.throwIfAborted();
    const offset = entries.length;
    const page = await reader.tree(name, offset, signal);
    if (page.source !== version.source || page.entry_count !== version.entry_count || page.offset !== offset || !Array.isArray(page.entries) || page.entries.length > sourceTreePageEntries || page.entries.length > version.entry_count - offset) throw new Error("Source tree page differs from its frozen version.");
    for (const raw of page.entries as readonly unknown[]) {
      const entry = checkedSourceTreeEntry(raw, version.commit.length === 40 ? 40 : 64);
      const current = Buffer.from(entry.path, "utf8");
      if (previous !== null && Buffer.compare(previous, current) >= 0) throw new Error("Source tree paths are duplicated or unordered.");
      previous = current;
      entries.push(entry);
    }
    const next = entries.length < version.entry_count ? entries.length : null;
    if (page.next_offset !== next || (next !== null && entries.length === offset)) throw new Error("Source tree paging made no progress.");
    if (next === null) break;
  }
  if (entries.length !== version.entry_count || listingDigestOf(entries) !== version.listing_digest) throw new Error("Source listing differs from its frozen digest and count.");
  return entries;
}

/** A source version's `listing_digest`: every entry of its tree in path order, one canonical JSON line each. */
export function listingDigestOf(entries: readonly SourceTreeEntry[]): string {
  const digest = createHash("sha256");
  for (const entry of entries) digest.update(`${canonicalJsonText(entry)}\n`);
  return `sha256:${digest.digest("hex")}`;
}

/** Whether a source version selects the entry at `file`: under one of its `paths`, or any when it names none. */
export function selects(paths: readonly string[], file: string): boolean {
  return paths.length === 0 || paths.some((selection) => file === selection || file.startsWith(`${selection}/`));
}

function selectedEntries(entries: readonly SourceTreeEntry[], version: FrozenSourceVersion): SourceTreeEntry[] {
  const selected = entries.filter((entry) => selects(version.paths, entry.path));
  const windowsPaths = new Map<string, string>();
  let bytes = 0;
  for (const entry of selected) {
    if (entry.mode !== "100644" && entry.mode !== "100755") throw new Error("Selected source files must be regular files.");
    if (process.platform === "win32") checkWindowsPath(entry.path, windowsPaths);
    bytes += entry.size;
    if (!Number.isSafeInteger(bytes) || bytes > version.selected_bytes) throw new Error("Source selection exceeds its frozen byte count.");
  }
  if (selected.length !== version.selected_count || bytes !== version.selected_bytes) throw new Error("Source selection differs from its frozen counts.");
  return selected;
}

function checkWindowsPath(file: string, paths: Map<string, string>): void {
  let prefix = "";
  for (const segment of file.split("/")) {
    if (/[. ]$/.test(segment) || /^(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)/i.test(segment)) throw new Error("Selected source path is unsafe on Windows.");
    prefix = prefix === "" ? segment : `${prefix}/${segment}`;
    const folded = prefix.toLowerCase();
    const existing = paths.get(folded);
    if (existing !== undefined && existing !== prefix) throw new Error("Selected source paths differ only in case on Windows.");
    paths.set(folded, prefix);
  }
}
