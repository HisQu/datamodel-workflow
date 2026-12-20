import { describe, expect, it } from "vitest";
import { listDisplaySegments, type SegmentNode } from "./documentSegments";

function node(
  segmentType: string,
  path: string,
  start: number,
  end: number,
  children: SegmentNode[] = [],
): SegmentNode {
  return { segmentType, path, start, end, context: null, children };
}

describe("listDisplaySegments", () => {
  it("preserves parent-owned prefix text and code-point offsets (BND06, content D-6)", () => {
    const text = "A😀 echo echo";
    const parts = listDisplaySegments(text, node("document", "", 0, 12, [node("line", "line.1", 3, 12)]));
    expect(parts.map((part) => part.text).join("")).toBe(text);
    expect(parts.map(({ segmentPath, text, start, end }) => [segmentPath, text, start, end])).toEqual([
      ["", "A😀 ", 0, 3],
      ["line.1", "echo echo", 3, 12],
    ]);
    // preserves nested prefixes, gaps and suffixes with stable piece keys (BND06).
    {
      const parts = () =>
        listDisplaySegments(
          "P😀 ab cd Z",
          node("entry", "", 0, 10, [
            node("branch", "branch.1", 3, 8, [
              node("word", "branch.1/word.1", 3, 5),
              node("word", "branch.1/word.2", 6, 8),
            ]),
          ]),
        );
      expect(parts().map(({ segmentPath, text, start, end }) => [segmentPath, text, start, end])).toEqual([
        ["", "P😀 ", 0, 3],
        ["branch.1/word.1", "ab", 3, 5],
        ["branch.1", " ", 5, 6],
        ["branch.1/word.2", "cd", 6, 8],
        ["", " Z", 8, 10],
      ]);
      expect(parts().map(({ displayKey, continuation }) => [displayKey, continuation])).toEqual([
        ['["",0]', undefined],
        [undefined, undefined],
        ['["branch.1",5]', undefined],
        [undefined, undefined],
        ['["",8]', true],
      ]);
    }
  });

  it("cuts by code points, so text after characters outside the BMP stays aligned", () => {
    // "𝔄" is one code point but two UTF-16 units; the server's offsets count it once.
    const text = "𝔄bt Fiktiv. 1. Erste Zeile.";
    const root = node("entry", "", 0, 27, [node("head", "head", 0, 11), node("subentry", "subentry.1", 12, 27)]);
    expect(listDisplaySegments(text, root)).toEqual([
      { segmentPath: "head", segmentType: "head", text: "𝔄bt Fiktiv.", start: 0, end: 11 },
      { segmentPath: "", segmentType: "entry", text: " ", start: 11, end: 12, displayKey: '["",11]' },
      { segmentPath: "subentry.1", segmentType: "subentry", text: "1. Erste Zeile.", start: 12, end: 27 },
    ]);
  });

  it("keeps nested paths and the whitespace owned by their parents (content D-6)", () => {
    const text = "Kopf. Satz eins. Satz zwei.";
    const root = node("entry", "", 0, 27, [
      node("head", "head", 0, 5),
      node("subentry", "subentry.1", 6, 27, [
        node("sentence", "subentry.1/sentence.1", 6, 16),
        node("sentence", "subentry.1/sentence.2", 17, 27),
      ]),
    ]);
    expect(listDisplaySegments(text, root).map((segment) => [segment.segmentPath, segment.text])).toEqual([
      ["head", "Kopf."],
      ["", " "],
      ["subentry.1/sentence.1", "Satz eins."],
      ["subentry.1", " "],
      ["subentry.1/sentence.2", "Satz zwei."],
    ]);
    // lists nothing for a document without split rules.
    expect(listDisplaySegments("Ein Dokument.", node("document", "", 0, 13))).toEqual([]);
  });
});
