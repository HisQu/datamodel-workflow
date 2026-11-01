import { expect, it } from "vitest";
import type { DocumentSegment } from "../../../../api/content/sourcesApi";
import type { InstanceStatement } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import { regestParts } from "./regestParts";

// A fictional register entry; no real person or source.
const segments: DocumentSegment[] = [
  { segmentPath: "head", segmentType: "head", text: "Ortwin Fabelmann, cleric of Sonstwo.", start: 0, end: 37 },
  { segmentPath: "subentry.1", segmentType: "subentry", text: "Provided to the altar of Nirgendheim.", start: 37, end: 75 },
  { segmentPath: "subentry.2", segmentType: "subentry", text: "Nothing more.", start: 75, end: 88 },
];
const statement = (number: number, spans: [number, number, string][]): InstanceStatement => ({
  number, iri: "", note: "", triples: [],
  evidence: spans.map(([start, end, quote]) => ({ segment: "d1@aaa#x", segmentIri: "", start, end, quote })),
});

it("places each accepted statement in the part that holds most of its words, in reading order, and only parts with statements", () => {
  // Spec: F94 / F64: a regest shows what was added when there is something; Daniel's viewer
  // lists a source text's statements in reading order.
  const parts = regestParts(segments, [{
    source: "t1#4",
    model: "c1@commit1",
    statements: [
      statement(1, [[50, 74, "altar of Nirgendheim"]]),
      statement(2, [[37, 45, "Provided"], [50, 55, "altar"]]),
      statement(3, [[0, 16, "Ortwin Fabelmann"]]),
    ],
  }]);
  expect([...parts.keys()]).toEqual(["head", "subentry.1"]);
  expect(parts.get("subentry.1")?.map((placed) => placed.key)).toEqual(["t1#4#2", "t1#4#1"]);
  expect(parts.get("subentry.1")?.[0]).toMatchObject({ source: "t1#4", modelCommit: "commit1" });
});
