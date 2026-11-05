import { expect, it } from "vitest";
import type { RegestView } from "../../../../api/knowledgeData/regestApi";
import { adaptRegest } from "./regestProjection";

it("renders ten sequential passages in offset order rather than identifier order", () => {
  // Spec: R4-R1-03: source identifiers do not decide document reading order.
  const sources = Array.from({ length: 10 }, (_, index) => ({ key: `subentry.${String(index + 1)}`, text: String(index + 1), start: index * 10, end: index * 10 + String(index + 1).length, parents: [] })).sort((a, b) => a.key.localeCompare(b.key));
  const shown = adaptRegest({ views: [{ source: null, view: { sources, nodes: [], relations: [], triples: [], labels: [] } }] }, { ref: { documentId: "fictional", version: "version" }, metadata: {} });
  expect(shown.document.segments.map((part) => part.text)).toEqual(["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]);
});

it("uses TTL source text, keeps code-point anchors and leaves cyclic/shared nodes readable", () => {
  // Spec: R4 / IM-DOCUMENTS, 5 Nov. A placed span after a supplementary character
  // keeps its document code-point offsets; unplaced nodes and graph edges survive.
  const view: RegestView = {
    sources: [{ key: "doc", text: "😀Ada", start: 0, end: 4, parents: [] }],
    nodes: [
      { key: "s", label: "Claim", roles: ["statement"], classes: [], members: [], anchors: [{ target: "target", source: "doc", start: 1, end: 4, quote: "Ada", status: "placed" }] },
      { key: "p", label: "Clause", roles: ["part"], classes: [], members: [], anchors: [{ target: null, source: null, start: null, end: null, quote: null, status: "missing" }] },
    ],
    relations: [{ source: "s", target: "p", predicate: "contains", label: "contains" }, { source: "p", target: "s", predicate: "contains", label: "contains" }], triples: [], labels: [],
  };
  const shown = adaptRegest({ views: [{ source: null, view }] }, { ref: { documentId: "fictional", version: "version" }, metadata: {} });
  expect(shown.document.fullText).toBe("😀Ada");
  expect(shown.marks).toEqual([{ key: "s", start: 1, end: 4, label: "#1 Claim" }]);
  expect(shown.unplaced.map((node) => node.key)).toEqual(["p"]);
  expect(shown.nodes.map((node) => node.key)).toEqual(["s", "p"]);
});
