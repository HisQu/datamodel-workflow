import { describe, expect, it } from "vitest";
import { decodeSelector } from "./selectorDecoders";

const TERMS = { kind: "ontology_terms", version: 3, term_kinds: ["class"], modules: [], filter: "all", render: "term_cards", annotation_properties: [] };

describe("decodeSelector", () => {
  it("round-trips source version paths and rejects unsupported versions and invalid selections", () => {
    const selector = { kind: "source_version", version: 1, paths: ["rg_json/rg1.json"] };
    expect(decodeSelector(JSON.parse(JSON.stringify(selector)))).toEqual(selector);
    expect(decodeSelector({ kind: "source_version", version: 1 })).toEqual({ ...selector, paths: [] });
    expect(() => decodeSelector({ ...selector, version: 2 })).toThrow("Unknown source_version version.");
    for (const paths of [[42], ["/absolute"], ["../outside"], ["a/./b"], ["a//b"], ["C:\\file"], [""], ["a".repeat(1001)], Array<string>(101).fill("a")]) {
      expect(() => decodeSelector({ ...selector, paths })).toThrow();
    }
  });

  it("keeps the artifact an ontology terms selector reads its annotation properties from", () => {
    const bound = { ...TERMS, annotation_properties_from: { item: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a" } };

    expect(decodeSelector(bound)).toEqual(bound);
  });

  it("adds no such field to a selector without one, so its stored form stays the same", () => {
    expect(decodeSelector(TERMS)).toEqual(TERMS);
  });

  it("reads an item named by a role the project's bindings fill (PG-5)", () => {
    const byRole = { kind: "item", version: 1, item: { role: "reference_vocabularies" } };

    expect(decodeSelector(byRole)).toEqual(byRole);
  });
});
