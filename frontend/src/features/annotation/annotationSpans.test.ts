import { describe, expect, it } from "vitest";
import {
  assignAnnotationSpanLanes,
  buildAnnotationTextSegments,
  hasValidAnnotationSpan,
} from "./annotationSpans";

describe("annotation span utilities", () => {
  it("puts the contained fictional claim closest to its words", () => {
    // Spec: P3 and Daniel's measure(): shorter contained spans sit nearest the text.
    const spans = [
      { type: "Petition", value: "Ada asks for a post", start: 0, end: 19 },
      { type: "Person", value: "Ada", start: 0, end: 3 },
      { type: "Post", value: "a post", start: 13, end: 19 },
    ];
    const lanes = assignAnnotationSpanLanes(spans.map((annotation) => ({ annotation, top: 0, bottom: 16, left: annotation.start * 10, right: annotation.end * 10, label: annotation.type })));
    const outer = lanes.find((piece) => piece.annotation.type === "Petition");
    expect(lanes.find((piece) => piece.annotation.type === "Person")?.lane).toBeLessThan(outer?.lane ?? 0);
    expect(lanes.find((piece) => piece.annotation.type === "Post")?.lane).toBeLessThan(outer?.lane ?? 0);
  });
  it("preserves existing valid spans", () => {
    const entity = { type: "Person", value: "Abardus", start: 0, end: 7 };

    expect(hasValidAnnotationSpan("Abardus Alamannus", entity)).toBe(true);
  });

  it("splits text into overlap-aware annotation segments", () => {
    const segments = buildAnnotationTextSegments("abcdef", [
      { type: "Outer", value: "abcd", start: 0, end: 4 },
      { type: "Inner", value: "bc", start: 1, end: 3 },
    ]);

    expect(
      segments.map((segment) => ({
        text: segment.text,
        labels: segment.annotations.map((annotation) => annotation.type),
      }))
    ).toEqual([
      { text: "a", labels: ["Outer"] },
      { text: "bc", labels: ["Outer", "Inner"] },
      { text: "d", labels: ["Outer"] },
      { text: "ef", labels: [] },
    ]);
  });

  it("packs nested and crossing spans per line, a lane apart only where they share text", () => {
    // Spec: #209 5.1 replaces P3's label bounds: another lane only where spans overlap; a label fits its bar.
    const outer = { type: "Petition", value: "Ada asks for a post in Utopia", start: 0, end: 30 };
    const inner = { type: "Person", value: "Ada", start: 0, end: 3 };
    const crossing = { type: "Claim", value: "asks for a post in", start: 4, end: 25 };
    const beside = { type: "Office", value: "a post", start: 31, end: 37 };
    const pieces = [
      { annotation: outer, top: 0, bottom: 16, left: 0, right: 200, label: "#1" },
      { annotation: inner, top: 0, bottom: 16, left: 0, right: 20, label: "P" },
      { annotation: crossing, top: 0, bottom: 16, left: 25, right: 165, label: "Claim" },
      { annotation: beside, top: 0, bottom: 16, left: 205, right: 245, label: "Of" },
      { annotation: outer, top: 40, bottom: 56, left: 0, right: 40, label: "#1" },
    ];
    const packed = assignAnnotationSpanLanes(pieces);
    expect(packed.map(({ annotation, top, lane }) => [annotation.type, top, lane])).toEqual([
      ["Person", 0, 0], ["Office", 0, 0], ["Claim", 0, 0], ["Petition", 0, 1], ["Petition", 40, 0],
    ]);
    for (const left of packed) for (const right of packed) {
      if (left === right || left.top !== right.top || left.lane !== right.lane) continue;
      expect(left.annotation.end <= right.annotation.start || right.annotation.end <= left.annotation.start).toBe(true);
    }
  });

  it("keeps neighbouring spans that share no text in one lane, however wide their labels were measured", () => {
    // Spec: #209 5.1 (tester): two Institution bars side by side were pushed into a second lane by their labels' width.
    const first = { type: "Institution", value: "Mill Abbey", start: 0, end: 10 };
    const second = { type: "Institution", value: "Hall", start: 15, end: 19 };
    // As the editor measured them before: each label, centred on its bar, wider than its words.
    const pieces = [
      { annotation: first, top: 0, bottom: 16, left: 0, right: 70, label: "Institution", labelLeft: 0, labelWidth: 80 },
      { annotation: second, top: 0, bottom: 16, left: 105, right: 133, label: "Institution", labelLeft: 79, labelWidth: 80 },
    ];
    expect(assignAnnotationSpanLanes(pieces).map((piece) => piece.lane)).toEqual([0, 0]);
  });
});
