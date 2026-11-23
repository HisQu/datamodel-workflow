import { expect, it } from "vitest";
import type { RegestSource } from "../../../../api/knowledgeData/regestApi";
import { regestDocument } from "./regestProjection";

const fictional = { ref: { documentId: "fictional", version: "version" }, metadata: {} };
const text = (sources: RegestSource[]) => regestDocument({ sources, results: [], anchors: new Map() }, fictional);
const source = (key: string, words: string, start: number, parents: string[] = [], kind: string | null = null, ordinal: number | null = null): RegestSource => ({ key, text: words, start, end: start + Array.from(words).length, parents, kind, ordinal });

it("renders ten sequential passages in offset order rather than identifier order", () => {
  // Spec: R4-R1-03: source identifiers do not decide document reading order.
  const sources = Array.from({ length: 10 }, (_, index) => source(`subentry.${String(index + 1)}`, String(index + 1), index * 10)).sort((a, b) => a.key.localeCompare(b.key));
  expect(text(sources).document.segments.map((part) => part.text)).toEqual(["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]);
});

it("keeps the graph's text once, parent gaps at their code-point offsets (BND06, content D-6)", () => {
  // Spec: IM-DOCUMENTS, 5 Nov: the text comes from the graph; a parent's own words between its parts stay.
  const shown = text([
    source("urn:root", "P😀 ab cd Z", 0),
    source("urn:branch", "ab cd", 3, ["urn:root"]),
    source("urn:word1", "ab", 3, ["urn:branch"]),
    source("urn:word2", "cd", 6, ["urn:branch"]),
  ]);
  expect(shown.document.fullText).toBe("P😀 ab cd Z");
  expect(shown.document.segments.map(({ text: words, start, end }) => [words, start, end])).toEqual([
    ["P😀 ", 0, 3], ["ab", 3, 5], [" ", 5, 6], ["cd", 6, 8], [" Z", 8, 10],
  ]);
});

it("names a part by the graph's part facts, never by its key", () => {
  // Spec: #202 step 8: readable names; graph keys stay internal.
  const shown = text([source("urn:doc", "Head. Text.", 0), source("urn:head", "Head.", 0, ["urn:doc"], "head"), source("urn:text", "Text.", 6, ["urn:doc"], "subentry", 2)]);
  expect([...shown.names.keys()]).toEqual(["urn:head", "urn:text"]);
  expect([...shown.names.values()].some((name) => name.includes("urn:"))).toBe(false);
  expect(shown.names.get("urn:text")).toMatch(/2/);
});
