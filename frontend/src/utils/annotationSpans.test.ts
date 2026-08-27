import {
  assignAnnotationSpanLanes,
  buildAnnotationTextSegments,
  hasValidAnnotationSpan,
  inferAnnotationSpans,
} from "./annotationSpans";

describe("annotation span utilities", () => {
  it("infers repeated values in the order entities are listed", () => {
    const result = inferAnnotationSpans("Nicolaus met Nicolaus and Nicolaus.", [
      { type: "Person", value: "Nicolaus" },
      { type: "Person", value: "Nicolaus" },
    ]);

    expect(result.omitted).toEqual([]);
    expect(result.spanned.map(({ start, end }) => [start, end])).toEqual([
      [0, 8],
      [13, 21],
    ]);
  });

  it("omits values that do not exactly occur after the current cursor", () => {
    const missing = { type: "Datum", value: "1445-03-15" };
    const result = inferAnnotationSpans("Datum 15. Maerz 1445.", [missing]);

    expect(result.spanned).toEqual([]);
    expect(result.omitted).toEqual([missing]);
  });

  it("can infer nested spans from ordered value pairs", () => {
    const result = inferAnnotationSpans("ecclesia B. Marie Virginis", [
      { type: "Institution", value: "ecclesia B. Marie Virginis" },
      { type: "Patrozinium", value: "B. Marie Virginis" },
    ]);

    expect(result.omitted).toEqual([]);
    expect(result.spanned.map(({ start, end }) => [start, end])).toEqual([
      [0, 26],
      [9, 26],
    ]);
  });

  it("preserves existing valid spans", () => {
    const entity = { type: "Person", value: "Abardus", start: 0, end: 7 };

    expect(hasValidAnnotationSpan("Abardus Alamannus", entity)).toBe(true);
    expect(inferAnnotationSpans("Abardus Alamannus", [entity]).spanned[0]).toBe(entity);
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
