import { describe, expect, it } from "vitest";
import type { AnnotationSet } from "../../api/threads/liveMessages";
import {
  documentOffsetsOf,
  groupByDocument,
  placeAnnotations,
  placeEvidence,
  type IndexedAnnotation,
} from "./annotationPlacement";

type Annotation = AnnotationSet["annotations"][number];

// Fictional text. "𝔄" is one code point but two UTF-16 units: the server counts code points.
const head = "𝔄 Ada Curator";
const petition = "cler. Valdorien. dioc.";
const fullText = `${head}\n${petition}`;
const headLength = Array.from(head).length; // 13 code points, 14 UTF-16 units
const document = {
  fullText,
  segments: [
    { segmentPath: "head", segmentType: "head", text: head, start: 0, end: headLength },
    {
      segmentPath: "petition.1",
      segmentType: "petition",
      text: petition,
      start: headLength + 1,
      end: headLength + 1 + petition.length,
    },
  ],
};
const annotation = (
  start: number,
  end: number,
  quote: string,
  label = "person",
  segment = "doc@v1#head",
): Annotation => ({ segment, start, end, quote, label, note: "" });
const indexed = (...annotations: Annotation[]): IndexedAnnotation[] =>
  annotations.map((item, index) => ({ index, annotation: item }));

describe("placing annotations in segments", () => {
  it("converts code points after an astral character to UTF-16 offsets in the segment", () => {
    const placement = placeAnnotations(document, indexed(annotation(2, 13, "Ada Curator")));
    const [placed] = placement.segments[0]?.annotations ?? [];
    expect(placed).toMatchObject({ id: "0", type: "person", value: "Ada Curator", start: 3, end: 14 });
    expect(head.slice(placed?.start, placed?.end)).toBe("Ada Curator");
    expect(placement.unplaced).toEqual([]);
  });

  it("keeps overlapping spans in later segments, relative to the segment", () => {
    const start = headLength + 1;
    const placement = placeAnnotations(
      document,
      indexed(
        annotation(start + 6, start + 22, "Valdorien. dioc.", "diocese", "doc@v1#petition.1"),
        annotation(start + 6, start + 16, "Valdorien.", "place", "doc@v1#petition.1"),
      ),
    );
    expect(placement.segments[1]?.annotations.map(({ type, start: from, end }) => [type, from, end])).toEqual([
      ["diocese", 6, 22],
      ["place", 6, 16],
    ]);
  });

  it("converts a span of the view back to the server's offsets", () => {
    const start = headLength + 1;
    const annotations = indexed(
      annotation(2, 13, "Ada Curator"),
      annotation(start + 6, start + 16, "Valdorien.", "place", "doc@v1#petition.1"),
    );
    const placement = placeAnnotations(document, annotations);
    const back = placement.segments.flatMap((segment) =>
      segment.annotations.map((span) => documentOffsetsOf(segment, span)),
    );
    expect(back).toEqual(annotations.map(({ annotation: { start: from, end } }) => ({ start: from, end })));
  });

  it("lists spans it cannot show instead of drawing them wrongly", () => {
    const placement = placeAnnotations(
      document,
      indexed(
        annotation(4, 4, "x"), // zero length
        annotation(90, 95, "Ada"), // out of range
        annotation(2, headLength + 6, "Ada Curator\ncler."), // across two segments
        annotation(2, 5, "Eve"), // quote not the text there
      ),
    );
    expect(placement.segments.flatMap((segment) => segment.annotations)).toEqual([]);
    expect(placement.unplaced.map(({ index }) => index)).toEqual([0, 1, 2, 3]);
  });

  it("shows a document without segments as one text", () => {
    const placement = placeAnnotations({ fullText: head, segments: [] }, indexed(annotation(2, 5, "Ada")));
    expect(placement.segments).toHaveLength(1);
    expect(placement.segments[0]).toMatchObject({ segmentPath: "", text: head });
    expect(placement.segments[0]?.annotations[0]).toMatchObject({ start: 3, end: 6 });
  });

  it("groups annotations by the document version of their segment, the set's document first", () => {
    const set: AnnotationSet = {
      output_kind: "annotations",
      document: "doc@v1",
      label_list: "labels@v1",
      annotations: [annotation(0, 1, "a", "person", "other@v2#head"), annotation(0, 1, "b")],
    };
    const groups = groupByDocument(set);
    expect([...groups.keys()]).toEqual(["doc@v1", "other@v2"]);
    expect(groups.get("doc@v1")?.map(({ index }) => index)).toEqual([1]);
  });

  it("holds every document the set anchors, even one without annotations, so a review can add to it", () => {
    const set: AnnotationSet = {
      output_kind: "annotations",
      document: "doc@v1",
      documents: ["doc@v1", "chapter@v3"],
      label_list: "labels@v1",
      annotations: [annotation(0, 1, "b")],
    };
    expect([...groupByDocument(set)].map(([document, annotations]) => [document, annotations.length])).toEqual([
      ["doc@v1", 1],
      ["chapter@v3", 0],
    ]);
  });
});

describe("placing evidence in segments", () => {
  it("keeps a statement's label with each piece of its words, in every part they run over", () => {
    // Spec: Johannes, 4 Nov 10:46, "I don'T see the spans": a statement's words are drawn as the annotations' labelled
    // bars, "#n kind" at the span (orchestrator, 10:47), so each piece in each part carries the label.
    const placed = placeEvidence(document, [
      { key: "r#1", start: 2, end: headLength + 6, label: "#1 Petition", tone: "urn:Petition" },
    ]);
    // Each piece also says where the words go on, so a bracket closes only at their ends (document-view.md A5).
    expect(placed.get("head")).toEqual([
      { key: "r#1", start: 3, end: 14, label: "#1 Petition", tone: "urn:Petition", runsOn: true },
    ]);
    expect(placed.get("petition.1")).toEqual([
      { key: "r#1", start: 0, end: 5, label: "#1 Petition", tone: "urn:Petition", runsFromBefore: true },
    ]);
  });
});
