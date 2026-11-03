import fs from "node:fs";
import path from "node:path";

/** A file's key: its digest's algorithm and hex digits (`fileDigest.ts`, `cacheKeyOf`). */
const keyPattern = /^(?:sha256-[0-9a-f]{64}|git-blob-sha1-[0-9a-f]{40}|git-blob-sha256-[0-9a-f]{64})$/;
const maximumEntries = 200_000;

/**
 * The key of a file the cache held before files were named by digest algorithm, `null` for
 * one it no longer keeps: a unit's text was `text-<SHA-256>`, a source file `blob-<Git blob
 * ID>`, a scope's manifest `manifest-<digest>` (now the server's).
 */
function currentKeyOf(name: string): string | null {
  if (/^text-[0-9a-f]{64}$/.test(name)) return `sha256-${name.slice(5)}`;
  if (/^blob-[0-9a-f]{40}$/.test(name)) return `git-blob-sha1-${name.slice(5)}`;
  if (/^blob-[0-9a-f]{64}$/.test(name)) return `git-blob-sha256-${name.slice(5)}`;
  return null;
}

/**
 * The files of file sets kept on this PC between runs, by content digest: a byte-bounded disk
 * LRU (`[cache] maximum_megabytes`). Active runs copy files out, so eviction cannot break a
 * tool, and every copy is checked against its digest again before a tool sees it.
 */
export class FileCache {
  private readonly entries = new Map<string, number>();
  private bytes = 0;

  constructor(private readonly directory: string, private readonly maximumBytes: number) {
    if (!Number.isSafeInteger(maximumBytes) || maximumBytes < 0) throw new Error("The file cache bound must be a nonnegative integer.");
    fs.mkdirSync(directory, { recursive: true });
    // An explicitly bounded index, even if a previous configuration allowed more files.
    const listing = fs.opendirSync(directory);
    try {
      for (let entry = listing.readSync(); entry !== null; entry = listing.readSync()) {
        if (!entry.isFile()) continue;
        const name = keyPattern.test(entry.name) ? entry.name : this.renamed(entry.name);
        if (name === null) continue;
        this.entries.set(name, fs.statSync(this.file(name)).size);
        this.bytes += this.entries.get(name) ?? 0;
        if (this.entries.size > maximumEntries) this.evict();
      }
    } finally { listing.closeSync(); }
    const ordered = [...this.entries].sort(([left], [right]) => fs.statSync(this.file(left)).mtimeMs - fs.statSync(this.file(right)).mtimeMs);
    this.entries.clear();
    for (const entry of ordered) this.entries.set(...entry);
    this.trim();
  }

  get sizeBytes(): number { return this.bytes; }

  copy(key: string, destination: string): boolean {
    const size = this.entries.get(key);
    if (size === undefined) return false;
    try {
      if (fs.statSync(this.file(key)).size !== size) { this.remove(key); return false; }
      fs.copyFileSync(this.file(key), destination);
      const now = new Date();
      fs.utimesSync(this.file(key), now, now);
    } catch {
      this.remove(key);
      return false;
    }
    this.entries.delete(key);
    this.entries.set(key, size);
    return true;
  }

  put(key: string, source: string): void {
    if (!keyPattern.test(key)) throw new Error("Invalid file cache key.");
    const size = fs.statSync(source).size;
    this.remove(key);
    if (this.maximumBytes === 0 || size > this.maximumBytes) return;
    while (this.bytes + size > this.maximumBytes || this.entries.size >= maximumEntries) this.evict();
    fs.copyFileSync(source, this.file(key));
    this.entries.set(key, size);
    this.bytes += size;
  }

  remove(key: string): void {
    const size = this.entries.get(key);
    if (size === undefined) return;
    fs.rmSync(this.file(key), { force: true });
    this.entries.delete(key);
    this.bytes -= size;
  }

  /** An entry the cache kept under its earlier name, renamed once to its key; any other file of the cache's own is removed. */
  private renamed(name: string): string | null {
    const key = currentKeyOf(name);
    try {
      if (key === null) {
        if (/^manifest-[0-9a-f]{64}$/.test(name)) fs.rmSync(this.file(name), { force: true });
        return null;
      }
      fs.renameSync(this.file(name), this.file(key));
      return key;
    } catch {
      return null;
    }
  }

  private trim(): void {
    while (this.entries.size > 0 && (this.maximumBytes === 0 || this.bytes > this.maximumBytes || this.entries.size > maximumEntries)) this.evict();
  }

  private evict(): void {
    const oldest = this.entries.keys().next().value;
    if (oldest === undefined) throw new Error("The file cache index is inconsistent.");
    this.remove(oldest);
  }

  private file(key: string): string { return path.join(this.directory, key); }
}
