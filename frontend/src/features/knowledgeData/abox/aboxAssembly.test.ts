import { describe, expect, it } from "vitest";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { VitaAssembly } from "../../../api/threads/batchesApi";
import { assembleResults } from "./aboxViewModel";

const vita = "vita@version";
const triple = '<urn:person> <urn:name> "Invented" .';
function statement(number: number, start = 0, document = vita): InstanceStatement {
  return { number, iri: `urn:statement:${String(number)}`, note: "", triples: [triple], evidence: [{ segment: `${document}#head`, segmentIri: "urn:head", start, end: start + 3, quote: "abc" }] };
}
const manifest: VitaAssembly = { vita, complete: false, missingUnits: ["u3"], partOutputs: ["a#1", "b#2"], membership: [["a#1", "b#2"]], digest: "sha256:test" };
const results = [{ source: "a#1", instanceStatements: [statement(1), statement(2, 0, "other")] }, { source: "b#2", instanceStatements: [statement(1, 5)] }];

describe("vita ABox assembly", () => {
  it("deduplicates triples, merges evidence and follows manifest order and membership", () => {
    const union = assembleResults(manifest, [...results].reverse());
    expect(union.statements).toHaveLength(1);
    expect(union.membership).toEqual(manifest.membership);
    expect(union.statements[0]?.evidence.map((span) => [span.segment, span.start, span.end])).toEqual([[`${vita}#head`, 0, 3], [`${vita}#head`, 5, 8]]);
  });
  it("retains partial and complete manifest state", () => {
    expect(assembleResults(manifest, results)).toMatchObject({ complete: false, missingUnits: ["u3"] });
    expect(assembleResults({ ...manifest, complete: true, missingUnits: [] }, results)).toMatchObject({ complete: true, missingUnits: [] });
  });
  it("refuses mismatched membership or unavailable parts", () => {
    expect(() => assembleResults({ ...manifest, membership: [["a#1"]] }, results)).toThrow("membership");
    expect(() => assembleResults(manifest, [])).toThrow("Missing part output");
  });
  it("deduplicates statements with reordered triples and keeps distinct statements numbered", () => {
    const second = '<urn:person> <urn:type> <urn:Person> .';
    const parts = [{ source: "a#1", instanceStatements: [{ ...statement(1), triples: [triple, second] }, { ...statement(2), triples: [second] }] }, { source: "b#2", instanceStatements: [{ ...statement(1), triples: [second, triple] }] }];
    const union = assembleResults({ ...manifest, membership: [["a#1", "b#2"], ["a#1"]] }, parts);
    expect(union.statements.map((statement) => statement.number)).toEqual([1, 2]);
  });
});
