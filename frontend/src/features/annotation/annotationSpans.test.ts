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
    const lanes = assignAnnotationSpanLanes(spans.map((annotation) => ({ annotation, top: 0, bottom: 16, left: annotation.start * 10, right: annotation.end * 10, labelLeft: annotation.start * 10, labelWidth: 30, label: annotation.type })));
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

  it("packs nested and crossing spans per line without collisions between labels or bars", () => {
    // Spec: P3 replaces the global longest-first layout: labels occupy space even beyond a short span.
    const outer = { type: "Petition", value: "Ada asks for a post in Utopia", start: 0, end: 30 };
    const inner = { type: "Person", value: "Ada", start: 0, end: 3 };
    const crossing = { type: "Claim", value: "asks for a post in", start: 4, end: 25 };
    const beside = { type: "Office", value: "a post", start: 31, end: 37 };
    const pieces = [
      { annotation: outer, top: 0, bottom: 16, left: 0, right: 200, labelLeft: 40, labelWidth: 100, label: "#1 Petition" },
      { annotation: inner, top: 0, bottom: 16, left: 20, right: 50, labelLeft: 0, labelWidth: 80, label: "Person" },
      { annotation: crossing, top: 0, bottom: 16, left: 40, right: 180, labelLeft: 55, labelWidth: 110, label: "#2 Claim" },
      { annotation: beside, top: 0, bottom: 16, left: 85, right: 95, labelLeft: 55, labelWidth: 100, label: "Office" },
      { annotation: outer, top: 40, bottom: 56, left: 0, right: 40, labelLeft: 0, labelWidth: 100, label: "#1 Petition" },
    ];
    const packed = assignAnnotationSpanLanes(pieces);
    expect(packed.map(({ annotation, top, lane }) => [annotation.type, top, lane])).toEqual([
      ["Person", 0, 0], ["Office", 0, 1], ["Claim", 0, 2], ["Petition", 0, 3], ["Petition", 40, 0],
    ]);
    for (const left of packed) for (const right of packed) {
      if (left === right || left.top !== right.top || left.lane !== right.lane) continue;
      expect(Math.max(left.right, left.labelLeft + left.labelWidth) + 4 <= Math.min(right.left, right.labelLeft)
        || Math.max(right.right, right.labelLeft + right.labelWidth) + 4 <= Math.min(left.left, left.labelLeft)).toBe(true);
    }
    const resized = assignAnnotationSpanLanes(pieces.map((piece) => ({ ...piece, left: piece.left / 2, right: piece.right / 2 })));
    expect(new Set(resized.map((piece) => piece.annotation))).toEqual(new Set([outer, inner, crossing, beside]));
  });
});
