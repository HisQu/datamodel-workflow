/**
 * Spec: the server freezes a source scope and lists a source version; the connector verifies
 * both before a tool reads them. schema/source-inputs/golden.json holds one of each, made by
 * the server's producers (server/tests/threads/frozen_scopes/test_source_inputs_golden.py
 * holds them to it): the connector's rules give exactly its digests and selection.
 */
import fs from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { sha256Digest } from "../../src/protocol/canonicalJson.js";
import { listingDigestOf, selects } from "../../src/tools/sourceInputs/sourceVersions.js";
import { ScopeDigest } from "../../src/tools/sourceInputs/stage.js";
import { frozenSourceScope, type FrozenSourceScope, type FrozenSourceUnit, type SourceTreeEntry } from "../../src/tools/sourceInputs/types.js";

interface Golden {
  readonly scope: {
    readonly versions: Pick<FrozenSourceScope, "content_version" | "corpus_version" | "rendering_version">;
    readonly texts: readonly { readonly unit: string; readonly text: string }[];
    readonly units: readonly FrozenSourceUnit[];
    readonly scope_digest: string;
  };
  readonly source_version: {
    readonly entries: readonly SourceTreeEntry[];
    readonly listing_digest: string;
    readonly paths: readonly string[];
    readonly selected: readonly string[];
  };
}

const golden = JSON.parse(fs.readFileSync(fileURLToPath(new URL("../../../schema/source-inputs/golden.json", import.meta.url)), "utf8")) as Golden;

describe("the server's golden source inputs (schema/source-inputs/golden.json)", () => {
  it("verifies the golden scope: each text's digest and size, and the scope's digest", () => {
    const { versions, texts, units, scope_digest } = golden.scope;
    const byUnit = new Map(texts.map((text) => [text.unit, text.text]));
    for (const unit of units) {
      const text = byUnit.get(unit.unit) ?? "";
      expect([sha256Digest(text), Buffer.byteLength(text, "utf8")]).toEqual([unit.text_sha256, unit.size_bytes]);
    }
    const digest = new ScopeDigest(versions);
    for (const unit of units) digest.add(unit);
    expect(digest.digest()).toBe(scope_digest);
  });

  it("checks a scope's descriptor against C's published contract before reading it: the golden one passes, one without its scope or with a field C doesn't know is refused (C3-09)", () => {
    const { versions, units, scope_digest } = golden.scope;
    const descriptor = { format: "dmw-source-scope/1", scope: { kind: "fictional" }, scope_digest, unit_count: units.length, ...versions };
    expect(frozenSourceScope(descriptor)).toEqual(descriptor);
    const { scope: _scope, ...withoutScope } = descriptor;
    expect(() => frozenSourceScope(withoutScope)).toThrow("Invalid frozen source scope descriptor.");
    expect(() => frozenSourceScope({ ...descriptor, unit_texts: [] })).toThrow("Invalid frozen source scope descriptor.");
  });

  it("verifies the golden listing's digest and selects the same paths", () => {
    const { entries, listing_digest, paths, selected } = golden.source_version;
    expect(listingDigestOf(entries)).toBe(listing_digest);
    expect(entries.filter((entry) => selects(paths, entry.path)).map((entry) => entry.path)).toEqual(selected);
  });
});
