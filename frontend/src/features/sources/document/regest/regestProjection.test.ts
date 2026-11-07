import { expect, it } from "vitest";
import type { RegestView } from "../../../../api/knowledgeData/regestApi";
import { placeEvidence } from "../../../annotation";
import { adaptRegest } from "./regestProjection";

it("renders ten sequential passages in offset order rather than identifier order", () => {
  // Spec: R4-R1-03: source identifiers do not decide document reading order.
  const sources = Array.from({ length: 10 }, (_, index) => ({ key: `subentry.${String(index + 1)}`, text: String(index + 1), start: index * 10, end: index * 10 + String(index + 1).length, parents: [] })).sort((a, b) => a.key.localeCompare(b.key));
  const shown = adaptRegest({ views: [{ source: null, view: { sources, nodes: [], relations: [], triples: [], labels: [] } }] }, { ref: { documentId: "fictional", version: "version" }, metadata: {} });
  expect(shown.document.segments.map((part) => part.text)).toEqual(["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]);
});

// Contract: RegestAnchor.source identifies the source; offsets remain global code points
// (regest_anchors.py). DocumentParts consumes placeEvidence's per-segment UTF-16 marks.
function projected(sources: RegestView["sources"], source: string | null | undefined, start: number, end: number) {
  const view: RegestView = { sources, nodes: [{ key: "claim", label: null, roles: ["statement"], classes: [], members: [], anchors: [{ target: "target", ...(source === undefined ? {} : { source }), start, end, quote: null, status: "placed" }] }], relations: [], triples: [], labels: [] };
  return adaptRegest({ views: [{ source: null, view }] }, { ref: { documentId: "fictional", version: "version" }, metadata: {} });
}

it("preserves parent-owned source text and evidence geometry (BND06, content D-6)", () => {
  const shown = projected([
    { key: "root", text: "A😀 echo echo", start: 0, end: 12, parents: [] },
    { key: "child", text: "echo echo", start: 3, end: 12, parents: ["root"] },
  ], "root", 1, 2);
  expect(shown.document.segments.map((part) => part.text).join("")).toBe("A😀 echo echo");
  expect(shown.document.segments.map(({ segmentPath, text, start, end }) => [segmentPath, text, start, end])).toEqual([
    ["root", "A😀 ", 0, 3], ["child", "echo echo", 3, 12],
  ]);
  expect([...placeEvidence(shown.document, shown.marks).values()]).toEqual([[{ key: "claim", start: 1, end: 3, label: "#1" }]]);
  expect([...shown.byPart.values()].flat().map((node) => node.key)).toEqual(["claim"]);
});

it("keeps nested parent gaps and suffix evidence separate without repeated bars (BND06)", () => {
  const sources = [
    { key: "root", text: "P😀 ab cd Z", start: 0, end: 10, parents: [] },
    { key: "branch", text: "ab cd", start: 3, end: 8, parents: ["root"] },
    { key: "word1", text: "ab", start: 3, end: 5, parents: ["branch"] },
    { key: "word2", text: "cd", start: 6, end: 8, parents: ["branch"] },
  ];
  const shown = projected(sources, "root", 1, 10);
  expect(shown.document.segments.map(({ text, start, end }) => [text, start, end])).toEqual([
    ["P😀 ", 0, 3], ["ab", 3, 5], [" ", 5, 6], ["cd", 6, 8], [" Z", 8, 10],
  ]);
  expect([...placeEvidence(shown.document, shown.marks).values()].map((marks) => marks.map(({ start, end }) => [start, end]))).toEqual([[[1, 4]], [[0, 2]], [[0, 1]], [[0, 2]], [[0, 2]]]);
  const suffix = projected(sources, "root", 8, 10);
  expect([...suffix.byPart.keys()]).toEqual(['["root",8]']);
  expect([...suffix.byPart.values()].flat()).toHaveLength(1);
});

it("keeps a statement and its bars on the named second leaf despite identical offsets", () => {
  const shown = projected([
    { key: "first", text: "Other", start: 10, end: 15, parents: [] },
    { key: "second", text: "\u{1F600}Ada!", start: 10, end: 15, parents: [] },
  ], "second", 11, 14);
  expect([...shown.byPart].map(([key, nodes]) => [key, nodes.map((node) => node.key)])).toEqual([["second", ["claim"]]]);
  const bars = placeEvidence(shown.document, shown.marks);
  expect([...bars.keys()]).toEqual(["second"]);
  expect(bars.get("second")).toEqual([{ key: "claim", start: 2, end: 5, label: "#1" }]);
});

it.each(["root", "branch"])("restricts a %s anchor to descendant leaves without remapping global offsets", (source) => {
  const shown = projected([
    { key: "unrelated", text: "Other", start: 10, end: 15, parents: [] },
    { key: "root", text: "\u{1F600}Ada!", start: 10, end: 15, parents: [] },
    { key: "branch", text: "\u{1F600}Ada!", start: 10, end: 15, parents: ["root"] },
    { key: "left", text: "\u{1F600}A", start: 10, end: 12, parents: ["branch"] },
    { key: "right", text: "da!", start: 12, end: 15, parents: ["branch"] },
  ], source, 11, 14);
  expect([...shown.byPart.keys()]).toEqual(["left"]);
  expect([...placeEvidence(shown.document, shown.marks)]).toEqual([
    ["left", [{ key: "claim", start: 2, end: 3, label: "#1" }]],
    ["right", [{ key: "claim", start: 0, end: 2, label: "#1" }]],
  ]);
});

it.each(["unknown", null, undefined])("leaves an unknown or absent source (%s) unplaced rather than using another source's geometry", (source) => {
  const shown = projected([{ key: "other", text: "Ada", start: 0, end: 3, parents: [] }], source, 0, 3);
  expect(shown.byPart.size).toBe(0);
  expect(shown.unplaced.map((node) => node.key)).toEqual(["claim"]);
  expect([...placeEvidence(shown.document, shown.marks)]).toEqual([]);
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
  expect(shown.marks).toEqual([{ key: "s", start: 1, end: 4, label: "#1 Claim", segmentPath: "doc" }]);
  expect(shown.unplaced.map((node) => node.key)).toEqual(["p"]);
  expect(shown.nodes.map((node) => node.key)).toEqual(["s", "p"]);
});
