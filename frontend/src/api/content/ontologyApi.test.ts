import { describe, expect, it } from "vitest";
import { readModelVersionChecksBody } from "./modelVersionChecksApi";
import { readOntologyTermListing } from "./ontologyApi";

const checksBody = (readiness: Record<string, unknown>) => ({
  version: "content@" + "c".repeat(40),
  status: "pass",
  engine: "fictional engine",
  results: [],
  process: { status: "pass", results: [] },
  readiness,
  may_run_again: false,
});

const listing = (extra: Record<string, unknown>) => ({
  version: "content@" + "c".repeat(40),
  modules: [],
  terms: [],
  ...extra,
});

// Spec: b89, the orchestrator's notice of 4 Nov: GET .../ontology/terms gains the additive field
// `namespaces: [{prefix, namespace}]`, the namespaces the model's modules declare; the web reads it as optional, so a
// server without it still reads as declaring none.
describe("readOntologyTermListing", () => {
  it("reads the namespaces the model's modules declare", () => {
    const read = readOntologyTermListing(
      listing({ namespaces: [{ prefix: "ext", namespace: "https://example.invalid/fictional-extension#" }] }),
    );
    expect(read.namespaces).toEqual([{ prefix: "ext", namespace: "https://example.invalid/fictional-extension#" }]);
  });

  it("reads a listing without the field as declaring none", () => {
    expect(readOntologyTermListing(listing({})).namespaces).toEqual([]);
    // reads the pinned repositories as module B groups them, with the branch each follows.
    {
      const repositories = [
        { repository: "https://example.invalid/harbour/ontology", ref: "main" },
        { repository: "https://example.invalid/tides/ontology", ref: null },
      ];
      expect(readOntologyTermListing(listing({ upstream_repositories: repositories })).upstreamRepositories).toEqual(
        repositories,
      );
      expect(readOntologyTermListing(listing({})).upstreamRepositories).toEqual([]);
    }
  });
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
          {
            kind: "evidence_rehearsal",
            check_id: "ex@1",
            title: "A quoted monk",
            status: "fail",
            summary: "Evidence: not in its passage.",
            witness: false,
            findings: [],
            finding_count: 0,
          },
          {
            kind: "shape_terms",
            check_id: "sh@1",
            title: null,
            status: "fail",
            summary: "1 term the shapes name is not in the data model.",
            witness: false,
            findings: ["<https://example.invalid/fictional#source> (sh:path, no property of the data model)"],
            finding_count: 3,
          },
        ],
      }),
    );
    expect(read.readiness.status).toBe("fail");
    expect(read.readiness.summary).toBe("A case fails.");
    expect(read.readiness.cases.map(({ kind, status, title, summary }) => ({ kind, status, title, summary }))).toEqual([
      { kind: "evidence_rehearsal", status: "fail", title: "A quoted monk", summary: "Evidence: not in its passage." },
      { kind: "shape_terms", status: "fail", title: null, summary: "1 term the shapes name is not in the data model." },
    ]);
    // Its problems are its findings, which the one list shows by their terms' names (P-F).
    expect(read.readiness.cases[1]?.findings).toEqual([
      {
        message: "<https://example.invalid/fictional#source> (sh:path, no property of the data model)",
        severity: null,
      },
    ]);
    expect(read.readiness.cases[1]?.findingCount).toBe(3);
  });
});

// Spec: checks.md, reuse of a report: whether running a version's checks again may help is the server's to say, so the
// Data model page offers "Check this version" only where it says so.
describe("readModelVersionChecksBody's way out", () => {
  it("reads whether running the checks again may get further", () => {
    expect(
      readModelVersionChecksBody({
        ...checksBody({ status: "not_checked", summary: "", cases: [] }),
        may_run_again: true,
      }).mayRunAgain,
    ).toBe(true);
    expect(readModelVersionChecksBody(checksBody({ status: "not_checked", summary: "", cases: [] })).mayRunAgain).toBe(
      false,
    );
  });
});
