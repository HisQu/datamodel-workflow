import { describe, expect, it } from "vitest";
import { readOntologyTermListing } from "./ontologyApi";

const listing = (extra: Record<string, unknown>) => ({ version: "content@" + "c".repeat(40), modules: [], terms: [], ...extra });

// Spec: b89, the orchestrator's notice of 4 Nov: GET .../ontology/terms gains the additive field
// `namespaces: [{prefix, namespace}]`, the namespaces the model's modules declare; the web reads it as optional, so a
// server without it still reads as declaring none.
describe("readOntologyTermListing", () => {
  it("reads the namespaces the model's modules declare", () => {
    const read = readOntologyTermListing(listing({ namespaces: [{ prefix: "ext", namespace: "https://example.invalid/fictional-extension#" }] }));
    expect(read.namespaces).toEqual([{ prefix: "ext", namespace: "https://example.invalid/fictional-extension#" }]);
  });

  it("reads a listing without the field as declaring none", () => {
    expect(readOntologyTermListing(listing({})).namespaces).toEqual([]);
  });
});
