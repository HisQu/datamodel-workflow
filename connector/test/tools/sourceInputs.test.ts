import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { silentLogger } from "../../src/logging/logger.js";
import { canonicalJsonText, sha256Digest } from "../../src/protocol/canonicalJson.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { PythonEnvironments } from "../../src/tools/python/pythonEnvironments.js";
import { PythonToolRuntime } from "../../src/tools/python/pythonToolRuntime.js";
import { SourceInputCache } from "../../src/tools/sourceInputs/cache.js";
import type { FrozenSourceScope, FrozenSourceUnit, SourceInputReader, SourceUnitText } from "../../src/tools/sourceInputs/types.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import type { ToolRunSpecification } from "../../src/tools/toolRunTypes.js";
import { systemUv, temporaryDirectory, uvIsInstalled } from "../support/fixtures.js";

const contentVersion = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@" + "a".repeat(40);
const corpusVersion = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@" + "b".repeat(40);

function corpus(count: number, changed = false, kind: FrozenSourceUnit["kind"] = "document") {
  const texts: SourceUnitText[] = Array.from({ length: count }, (_, index) => {
    const text = `Invented registry entry ${String(index)}. ${"Fictional prose. ".repeat(12)}${changed && index === 0 ? "Changed." : ""} Fiktives Äon.\r\n`;
    return { unit: `urn:fictional:${String(index).padStart(6, "0")}`, text, text_sha256: sha256Digest(text), source_map: null };
  });
  const units: FrozenSourceUnit[] = texts.map((unit) => ({ unit: unit.unit, kind, text_sha256: unit.text_sha256, size_bytes: Buffer.byteLength(unit.text) }));
  const versions = { content_version: contentVersion, corpus_version: changed ? corpusVersion.replaceAll("b", "c") : corpusVersion, rendering_version: 1 as const };
  const hash = createHash("sha256").update(`${canonicalJsonText(versions)}\n`);
  for (const unit of units) hash.update(`${canonicalJsonText(unit)}\n`);
  const scope: FrozenSourceScope = { format: "dmw-source-scope/1", scope: kind === "statement" ? { kind: "accepted_instance_data", document: null } : { corpus: "bound" }, scope_digest: `sha256:${hash.digest("hex")}`, unit_count: count, ...versions };
  let pageReads = 0;
  let bodyReads = 0;
  let fetchedUnits = 0;
  const reader: SourceInputReader = {
    tree: () => { throw new Error("No source version in this fixture."); },
    blob: () => { throw new Error("No source version in this fixture."); },
    page: (_input, offset) => {
      pageReads += 1;
      const page = units.slice(offset, offset + 128);
      return Promise.resolve({ scope_digest: scope.scope_digest, unit_count: count, offset, next_offset: offset + page.length < count ? offset + page.length : null, units: page });
    },
    texts: (_input, wanted) => {
      bodyReads += 1;
      fetchedUnits += wanted.length;
      return Promise.resolve({ units: wanted.map((reference) => {
        const found = texts.find((unit) => unit.unit === reference);
        if (found === undefined) throw new Error("Unknown fictional source unit.");
        return found;
      }) });
    },
  };
  return { scope, reader, reads: () => ({ pageReads, bodyReads, fetchedUnits }) };
}

const counterTool = `import { iterTextUnits, readRequest, scopeDigest, writeResult } from "./dmw-tool-sdk.mjs";
let count = 0;
for (const unit of iterTextUnits("units")) {
  if (unit.unit !== "urn:fictional:" + String(count).padStart(6, "0") || !unit.text.startsWith("Invented registry")) throw new Error("Missing, duplicate or unordered unit.");
  count += 1;
}
writeResult({ report: { count, complete_count: readRequest().inputs.units.length, scope_digest: scopeDigest("units") } });`;

function specification(scope: FrozenSourceScope, index: number): ToolRunSpecification {
  return {
    runId: `0192f0d0-7777-7000-8000-${String(index).padStart(12, "0")}`, runtime: "node",
    tool: { name: "scope_counter", reference: contentVersion, fileName: "scope_counter.mjs", source: counterTool },
    parameters: {}, inputs: { units: { ...scope } }, model: null,
    workspaceFiles: {}, workspaceRoot: null, maximumWorkspaceFileBytes: 1024,
    limits: { timeoutMilliseconds: 60_000, memoryMegabytes: 64, maximumOutputBytes: 1024 * 1024, maximumResultBytes: 64 * 1024 },
    workspace: null, uploads: {},
  };
}

describe("frozen source inputs on the connector", () => {
  it.skipIf(!uvIsInstalled())("exposes the same local scoped iterator in a restricted Python tool", async () => {
    const dataDirectory = temporaryDirectory("python-source-inputs");
    const uv = await systemUv();
    const environments = new PythonEnvironments({ purpose: "tools", uv, pythonPreference: "managed", findLinks: [], installTimeoutMilliseconds: 300_000, uvCacheDirectory: null, directory: path.join(dataDirectory, "environments"), logger: silentLogger });
    const runtime = PythonToolRuntime.offer(uv, environments);
    if (runtime === null) throw new Error("uv did not start.");
    const runner = new ToolRunner({ dataDirectory, runtimes: [runtime], stderrLogBytes: 2048, logger: silentLogger });
    const fixture = corpus(32);
    const base = specification(fixture.scope, 7);
    const source = `# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "2026-10-01T00:00:00Z"
# ///
from dmw_tool_sdk import iter_text_units, read_request, scope_digest, write_result
count = sum(1 for unit in iter_text_units("units") if unit["text"].startswith("Invented registry") and unit["text"].endswith("\\r\\n"))
write_result({"report": {"count": count, "complete_count": len(read_request()["inputs"]["units"]), "scope_digest": scope_digest("units")}})
`;
    const result = await runner.run({ ...base, runtime: "python", tool: { ...base.tool, fileName: "scope_counter.py", source }, limits: { ...base.limits, memoryMegabytes: 256 } }, new AbortController().signal, null, fixture.reader);
    expect(result.outcome).toEqual({ kind: "completed", outputs: { report: { count: 32, complete_count: 32, scope_digest: fixture.scope.scope_digest } } });
  }, 300_000);

  it("runs 3,000 units exactly once, records the digest, and refetches nothing on the second run", async () => {
    const dataDirectory = temporaryDirectory("source-inputs");
    const maximumBytes = 4 * 1024 * 1024;
    const runner = new ToolRunner({ dataDirectory, runtimes: [new NodeToolRuntime()], stderrLogBytes: 2048, logger: silentLogger, maximumSourceCacheBytes: maximumBytes });
    const first = corpus(3000);
    const run = (index: number, fixture = first) => runner.run(specification(fixture.scope, index), new AbortController().signal, null, fixture.reader);
    const result = await run(1);
    expect(result.outcome).toEqual({ kind: "completed", outputs: { report: { count: 3000, complete_count: 3000, scope_digest: first.scope.scope_digest } } });
    expect(first.reads()).toEqual({ pageReads: 24, bodyReads: 24, fetchedUnits: 3000 });
    expect((await run(2)).outcome).toEqual(result.outcome);
    expect(first.reads()).toEqual({ pageReads: 24, bodyReads: 24, fetchedUnits: 3000 });
    const changed = corpus(3000, true);
    expect(changed.scope.scope_digest).not.toBe(first.scope.scope_digest);
    expect((await run(3, changed)).outcome).toEqual({ kind: "completed", outputs: { report: { count: 3000, complete_count: 3000, scope_digest: changed.scope.scope_digest } } });
    expect(changed.reads()).toEqual({ pageReads: 24, bodyReads: 1, fetchedUnits: 1 });
    const bytes = fs.readdirSync(path.join(dataDirectory, "source-cache")).reduce((total, file) => total + fs.statSync(path.join(dataDirectory, "source-cache", file)).size, 0);
    expect(bytes).toBeLessThanOrEqual(maximumBytes);
    expect(fs.readdirSync(path.join(dataDirectory, "tool-runs"))).toEqual([]);
  }, 180_000);

  it("stages accepted instance data, one statement unit each, like any source unit", async () => {
    const dataDirectory = temporaryDirectory("statement-inputs");
    const runner = new ToolRunner({ dataDirectory, runtimes: [new NodeToolRuntime()], stderrLogBytes: 2048, logger: silentLogger });
    const fixture = corpus(250, false, "statement");
    const result = await runner.run(specification(fixture.scope, 8), new AbortController().signal, null, fixture.reader);
    expect(result.outcome).toEqual({ kind: "completed", outputs: { report: { count: 250, complete_count: 250, scope_digest: fixture.scope.scope_digest } } });
    expect(fixture.reads()).toEqual({ pageReads: 2, bodyReads: 2, fetchedUnits: 250 });
  });

  it("refuses an oversized page, corrupt bodies and a missing turn read", async () => {
    const dataDirectory = temporaryDirectory("source-input-limits");
    const runner = new ToolRunner({ dataDirectory, runtimes: [new NodeToolRuntime()], stderrLogBytes: 1024, logger: silentLogger });
    const fixture = corpus(129);
    const oversized: SourceInputReader = { ...fixture.reader, page: async (...args) => { const page = await fixture.reader.page(...args); return { ...page, units: [...page.units, page.units[0] as FrozenSourceUnit] }; } };
    const result = await runner.run(specification(fixture.scope, 4), new AbortController().signal, null, oversized);
    expect(result.outcome).toMatchObject({ kind: "failed", reason: "input_unavailable" });
    const corrupt: SourceInputReader = { ...fixture.reader, texts: async (...args) => { const page = await fixture.reader.texts(...args); return { units: page.units.map((unit) => ({ ...unit, text: "corrupt" })) }; } };
    expect((await runner.run(specification(fixture.scope, 5), new AbortController().signal, null, corrupt)).outcome).toMatchObject({ kind: "failed", reason: "input_unavailable" });
    expect((await runner.run(specification(fixture.scope, 6), new AbortController().signal)).outcome).toMatchObject({ kind: "failed", reason: "input_unavailable" });
  });

  it("evicts least recently used payloads under a 100-byte cache bound", () => {
    const directory = temporaryDirectory("source-cache-lru");
    const cache = new SourceInputCache(path.join(directory, "cache"), 100);
    const source = path.join(directory, "source");
    fs.writeFileSync(source, "a".repeat(40));
    const key = (name: string) => `text-${name.repeat(64)}`;
    cache.put(key("a"), source);
    cache.put(key("b"), source);
    expect(cache.copy(key("a"), path.join(directory, "copy"))).toBe(true);
    cache.put(key("c"), source);
    expect(cache.sizeBytes).toBe(80);
    expect(cache.copy(key("b"), path.join(directory, "miss"))).toBe(false);
    expect(cache.copy(key("a"), path.join(directory, "hit"))).toBe(true);
  });
});
