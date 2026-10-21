import fs from "node:fs";
import path from "node:path";

const keyPattern = /^(?:(?:text|manifest)-[0-9a-f]{64}|blob-(?:[0-9a-f]{40}|[0-9a-f]{64}))$/;
const maximumEntries = 200_000;

/** A byte-bounded disk LRU. Active runs copy files, so eviction cannot break a tool. */
export class SourceInputCache {
  private readonly entries = new Map<string, number>();
  private bytes = 0;

  constructor(private readonly directory: string, private readonly maximumBytes: number) {
    if (!Number.isSafeInteger(maximumBytes) || maximumBytes < 0) throw new Error("The source cache bound must be a nonnegative integer.");
    fs.mkdirSync(directory, { recursive: true });
    // An explicitly bounded index, even if a previous configuration allowed more files.
    const listing = fs.opendirSync(directory);
    try {
      for (let entry = listing.readSync(); entry !== null; entry = listing.readSync()) {
        if (!keyPattern.test(entry.name) || !entry.isFile()) continue;
        this.entries.set(entry.name, fs.statSync(this.file(entry.name)).size);
        this.bytes += this.entries.get(entry.name) ?? 0;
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
    if (!keyPattern.test(key)) throw new Error("Invalid source cache key.");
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

  private trim(): void {
    while (this.entries.size > 0 && (this.maximumBytes === 0 || this.bytes > this.maximumBytes || this.entries.size > maximumEntries)) this.evict();
  }

  private evict(): void {
    const oldest = this.entries.keys().next().value;
    if (oldest === undefined) throw new Error("The source cache index is inconsistent.");
    this.remove(oldest);
  }

  private file(key: string): string { return path.join(this.directory, key); }
}
