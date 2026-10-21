import { describe, expect, it } from "vitest";
import { decodeSelector } from "./selectorDecoders";

const TERMS = { kind: "ontology_terms", version: 3, term_kinds: ["class"], modules: [], filter: "all", render: "term_cards", annotation_properties: [] };

describe("decodeSelector", () => {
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
