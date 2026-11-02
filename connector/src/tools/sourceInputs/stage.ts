import { createHash, type Hash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { canonicalJsonText, sha256Digest } from "../../protocol/canonicalJson.js";
import type { RunFolder } from "../runFolder.js";
import type { JsonValue } from "../toolRunTypes.js";
import type { SourceInputCache } from "./cache.js";
import { checkedSourceUnit, frozenSourceScope, sourcePageUnits, type FrozenSourceScope, type FrozenSourceUnit, type SourceInputReader, type SourceUnitText } from "./types.js";

/** Stage bounded pages, verify hashes, and expose a local iterator without credentials. */
export async function stageSourceInputs(folder: RunFolder, inputs: Readonly<Record<string, JsonValue>>, reader: SourceInputReader | null, cache: SourceInputCache, signal: AbortSignal): Promise<Readonly<Record<string, JsonValue>>> {
  const staged: Record<string, JsonValue> = {};
  for (const [name, value] of Object.entries(inputs)) {
    const scope = frozenSourceScope(value);
    if (scope === null) continue;
    if (reader === null) throw new Error("A frozen source scope needs an authenticated turn read.");
    if (!/^[a-z][a-z0-9_]{0,62}$/.test(name)) throw new Error("Invalid source input name.");
    const directory = path.join(folder.inputDirectory, name);
    fs.mkdirSync(directory);
    const references = path.join(directory, "references.jsonl");
    await stageManifest(name, scope, references, reader, cache, signal);
    const manifest = path.join(directory, "units.jsonl");
    const output = fs.openSync(manifest, "wx");
    try {
      let page: FrozenSourceUnit[] = [];
      for await (const unit of manifestUnits(references)) {
        signal.throwIfAborted();
        page.push(unit);
        if (page.length === sourcePageUnits) {
          await stagePage(name, page, directory, reader, cache, signal, output);
          page = [];
        }
      }
      if (page.length > 0) await stagePage(name, page, directory, reader, cache, signal, output);
    } finally { fs.closeSync(output); }
    // `scope` is what the server froze (a source scope, or a descriptor such as frozen document
    // records' sets and items); the tool reads it with the SDKs' `scope_of`/`scopeOf`.
    staged[name] = { format: "dmw-local-source/1", manifest, scope_digest: scope.scope_digest, unit_count: scope.unit_count, scope: scope.scope };
  }
  return staged;
}

async function stageManifest(name: string, scope: FrozenSourceScope, file: string, reader: SourceInputReader, cache: SourceInputCache, signal: AbortSignal): Promise<void> {
  const key = `manifest-${scope.scope_digest.slice(7)}`;
  if (cache.copy(key, file)) {
    try { await verifyManifest(file, scope, signal); return; }
    catch { cache.remove(key); fs.rmSync(file); signal.throwIfAborted(); }
  }
  const output = fs.openSync(file, "wx");
  try {
    let offset = 0;
    do {
      signal.throwIfAborted();
      const page = await reader.page(name, offset, signal);
      if (page.scope_digest !== scope.scope_digest || page.unit_count !== scope.unit_count || page.offset !== offset || !Array.isArray(page.units) || page.units.length > sourcePageUnits || page.units.length > scope.unit_count - offset) throw new Error("Source manifest page differs from the frozen scope.");
      for (const raw of page.units as readonly FrozenSourceUnit[]) fs.writeSync(output, `${JSON.stringify(checkedSourceUnit(raw))}\n`);
      offset += page.units.length;
      const next = offset < scope.unit_count ? offset : null;
      if (page.next_offset !== next || (page.units.length === 0 && next !== null)) throw new Error("Source manifest paging made no progress.");
      if (next === null) break;
    } while (offset < scope.unit_count);
  } finally { fs.closeSync(output); }
  await verifyManifest(file, scope, signal);
  cache.put(key, file);
}

/**
 * A frozen scope's digest (`scope_digest`): its versions, then each unit of its manifest in
 * order, one canonical JSON line each. The server computes the same when it freezes a scope.
 */
export class ScopeDigest {
  private readonly hash: Hash;

  constructor(versions: Pick<FrozenSourceScope, "content_version" | "corpus_version" | "rendering_version">) {
    this.hash = createHash("sha256").update(`${canonicalJsonText({ content_version: versions.content_version, corpus_version: versions.corpus_version, rendering_version: versions.rendering_version })}\n`);
  }

  add(unit: FrozenSourceUnit): void {
    this.hash.update(`${canonicalJsonText(unit)}\n`);
  }

  digest(): string {
    return `sha256:${this.hash.digest("hex")}`;
  }
}

async function verifyManifest(file: string, scope: FrozenSourceScope, signal: AbortSignal): Promise<void> {
  const digest = new ScopeDigest(scope);
  let count = 0;
  let previous: string | null = null;
  for await (const unit of manifestUnits(file)) {
    signal.throwIfAborted();
    count += 1;
    if (count > scope.unit_count || (previous !== null && Buffer.compare(Buffer.from(previous), Buffer.from(unit.unit)) >= 0)) throw new Error("Source manifest references are duplicated or unordered.");
    previous = unit.unit;
    digest.add(unit);
  }
  if (count !== scope.unit_count || digest.digest() !== scope.scope_digest) throw new Error("Source manifest does not match its frozen digest and count.");
}

async function* manifestUnits(file: string): AsyncGenerator<FrozenSourceUnit> {
  const stream = fs.createReadStream(file, { encoding: "utf8", highWaterMark: 64 * 1024 });
  let pending = "";
  try {
    for await (const raw of stream) {
      pending += raw as string;
      let newline: number;
      while ((newline = pending.indexOf("\n")) >= 0) {
        if (newline > 16 * 1024) throw new Error("Source manifest line exceeds its bound.");
        const line = pending.slice(0, newline);
        pending = pending.slice(newline + 1);
        yield checkedSourceUnit(JSON.parse(line) as FrozenSourceUnit);
      }
      if (pending.length > 16 * 1024) throw new Error("Source manifest line exceeds its bound.");
    }
    if (pending !== "") throw new Error("Incomplete source manifest.");
  } finally { stream.destroy(); }
}

async function stagePage(name: string, units: readonly FrozenSourceUnit[], directory: string, reader: SourceInputReader, cache: SourceInputCache, signal: AbortSignal, output: number): Promise<void> {
  const missing = new Map<string, FrozenSourceUnit>();
  for (const unit of units) {
    const file = localText(directory, unit);
    const key = textKey(unit);
    const exists = fs.existsSync(file) || cache.copy(key, file);
    if (!exists || !verifiedText(file, unit)) {
      cache.remove(key);
      fs.rmSync(file, { force: true });
      missing.set(unit.unit, unit);
    }
  }
  while (missing.size > 0) {
    signal.throwIfAborted();
    const result = await reader.texts(name, [...missing.keys()], signal);
    if (!Array.isArray(result.units) || result.units.length === 0 || result.units.length > missing.size) throw new Error("Source text paging made no progress.");
    for (const text of result.units as readonly SourceUnitText[]) {
      const expected = missing.get(text.unit);
      if (expected === undefined || text.text_sha256 !== expected.text_sha256 || typeof text.text !== "string" || Buffer.byteLength(text.text, "utf8") !== expected.size_bytes || sha256Digest(text.text) !== expected.text_sha256) throw new Error("Source text differs from the frozen unit.");
      const file = localText(directory, expected);
      fs.writeFileSync(file, text.text, "utf8");
      cache.put(textKey(expected), file);
      missing.delete(text.unit);
    }
  }
  for (const unit of units) fs.writeSync(output, `${JSON.stringify({ unit: unit.unit, text_sha256: unit.text_sha256, file: localText(directory, unit), source_map: null })}\n`);
}

function textKey(unit: FrozenSourceUnit): string { return `text-${unit.text_sha256.slice(7)}`; }
function localText(directory: string, unit: FrozenSourceUnit): string { return path.join(directory, unit.text_sha256.slice(7)); }
function verifiedText(file: string, unit: FrozenSourceUnit): boolean {
  return fs.statSync(file).size === unit.size_bytes && sha256Digest(fs.readFileSync(file, "utf8")) === unit.text_sha256;
}
