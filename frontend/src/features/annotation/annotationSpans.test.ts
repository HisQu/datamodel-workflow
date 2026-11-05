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
    const lanes = assignAnnotationSpanLanes(spans);
    expect(lanes[1]?.lane).toBeLessThan(lanes[0]?.lane ?? 0);
    expect(lanes[2]?.lane).toBeLessThan(lanes[0]?.lane ?? 0);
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

  it("assigns shorter overlapping spans to higher visual lanes", () => {
    const annotations = [
      { type: "Outer", value: "abcdef", start: 0, end: 6 },
      { type: "Inner", value: "bcd", start: 1, end: 4 },
      { type: "Sibling", value: "gh", start: 6, end: 8 },
    ];

    expect(
      assignAnnotationSpanLanes(annotations).map(({ annotation, lane }) => ({
        type: annotation.type,
        lane,
      }))
    ).toEqual([
      { type: "Outer", lane: 0 },
      { type: "Inner", lane: 1 },
      { type: "Sibling", lane: 0 },
    ]);
  });
});
