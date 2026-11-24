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
    const lanes = assignAnnotationSpanLanes(spans.map((annotation) => ({ annotation, top: 0, bottom: 16, left: annotation.start * 10, right: annotation.end * 10, label: annotation.type, chip: 0 })));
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

  it("packs nested and crossing spans per line, a lane apart only where they reach over each other", () => {
    // Spec: Daniel's viewer (orchestrator, 24 Nov): another lane only where marks, their chips included, would meet.
    const outer = { type: "Petition", value: "Ada asks for a post in Utopia", start: 0, end: 30 };
    const inner = { type: "Person", value: "Ada", start: 0, end: 3 };
    const crossing = { type: "Claim", value: "asks for a post in", start: 4, end: 25 };
    const beside = { type: "Office", value: "a post", start: 31, end: 37 };
    const pieces = [
      { annotation: outer, top: 0, bottom: 16, left: 0, right: 200, label: "#1", chip: 10 },
      { annotation: inner, top: 0, bottom: 16, left: 0, right: 20, label: "P", chip: 10 },
      { annotation: crossing, top: 0, bottom: 16, left: 25, right: 165, label: "Claim", chip: 10 },
      { annotation: beside, top: 0, bottom: 16, left: 205, right: 245, label: "Of", chip: 10 },
      { annotation: outer, top: 40, bottom: 56, left: 0, right: 40, label: "#1", chip: 10 },
    ];
    const packed = assignAnnotationSpanLanes(pieces);
    expect(packed.map(({ annotation, top, lane }) => `${annotation.type} ${String(top)}: ${String(lane)}`).sort()).toEqual([
      "Claim 0: 0", "Office 0: 0", "Person 0: 0", "Petition 0: 1", "Petition 40: 0",
    ]);
    for (const left of packed) for (const right of packed) {
      if (left === right || left.top !== right.top || left.lane !== right.lane) continue;
      expect(left.annotation.end <= right.annotation.start || right.annotation.end <= left.annotation.start).toBe(true);
    }
  });

  it("shows a chip wider than its words whole, a neighbour it would cover in the next lane", () => {
    // Spec: Daniel's viewer (orchestrator, 24 Nov): a label wider than its words shows whole, centred; lanes stack as his.
    const first = { type: "Place", value: "Utopia", start: 0, end: 6 };
    const near = { type: "Institution", value: "Hall", start: 9, end: 13 };
    const far = { type: "Institution", value: "Mill", start: 30, end: 34 };
    const pieces = [
      { annotation: first, top: 0, bottom: 16, left: 0, right: 40, label: "Place", chip: 40 },
      { annotation: near, top: 0, bottom: 16, left: 60, right: 90, label: "Institution", chip: 80 },
      { annotation: far, top: 0, bottom: 16, left: 200, right: 230, label: "Institution", chip: 80 },
    ];
    const lanes = Object.fromEntries(assignAnnotationSpanLanes(pieces).map((piece) => [piece.annotation.value, piece.lane]));
    expect(lanes).toEqual({ Hall: 0, Mill: 0, Utopia: 1 });
  });
});
