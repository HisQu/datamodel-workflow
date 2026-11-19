import { describe, expect, it } from "vitest";
import { readModelVersionChecksBody, readOntologyTermListing } from "./ontologyApi";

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

const checksBody = (readiness: Record<string, unknown>) => ({
  version: "content@" + "c".repeat(40),
  status: "pass",
  engine: "fictional engine",
  results: [],
  process: { status: "pass", results: [] },
  readiness,
});

// Spec: #216 cut 2 (ADR-0045): the checks of a version carry its readiness for its examples; each case reads as a
// check result, so the one list of check results shows it.
describe("readModelVersionChecksBody", () => {
  it("reads the version's readiness for its examples, each case as a check result", () => {
    const read = readModelVersionChecksBody(
      checksBody({
        status: "fail",
        summary: "A case fails.",
        cases: [
          { kind: "evidence_rehearsal", check_id: "ex@1", title: "A quoted monk", status: "fail", summary: "Evidence: not in its passage.", witness: false },
          { kind: "shape_terms", check_id: "sh@1", title: null, status: "pass", summary: "Names only the data model's terms.", witness: false },
        ],
      }),
    );
    expect(read.readiness.status).toBe("fail");
    expect(read.readiness.summary).toBe("A case fails.");
    expect(read.readiness.cases.map(({ kind, status, title, summary }) => ({ kind, status, title, summary }))).toEqual([
      { kind: "evidence_rehearsal", status: "fail", title: "A quoted monk", summary: "Evidence: not in its passage." },
      { kind: "shape_terms", status: "pass", title: null, summary: "Names only the data model's terms." },
    ]);
  });
});
