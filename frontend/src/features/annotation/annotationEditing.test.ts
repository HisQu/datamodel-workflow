import { describe, expect, it } from "vitest";
import type { AnnotationSet } from "../../api/threads/liveMessages";
import type { UiError } from "../../errors/uiError";
import { answerProblems, sameAnnotations, withAnnotation, withLabel, withoutAnnotation } from "./annotationEditing";

// Fictional annotations.
const set: AnnotationSet = {
  output_kind: "annotations",
  document: "doc@v1",
  label_list: "labels@v1",
  annotations: [
    { segment: "doc@v1#head", start: 0, end: 3, quote: "Ada", label: "person", note: "petitioner" },
    { segment: "doc@v1#head", start: 7, end: 15, quote: "Valdoria", label: "place", note: "" },
  ],
};

const refusal = (problems: unknown[]): UiError => ({
  kind: "problem",
  problem: {
    type: "urn:dmw:error:output_invalid", title: "Invalid output", status: 422, detail: "The answer is invalid.",
    instance: "", code: "output_invalid", requestId: "", details: { problems },
  },
});

describe("editing an annotation set", () => {
  it("adds a span last, without a note, and keeps the set's versions", () => {
    const added = withAnnotation(set, { segment: "doc@v1#head", start: 4, end: 6, quote: "of", label: "place" });
    expect(added.annotations).toHaveLength(3);
    expect(added.annotations[2]).toEqual({ segment: "doc@v1#head", start: 4, end: 6, quote: "of", label: "place", note: "" });
    expect({ ...added, annotations: [] }).toEqual({ ...set, annotations: [] });
  });

  it("changes a label and keeps the span and the agent's note", () => {
    expect(withLabel(set, 0, "place").annotations[0]).toEqual({ ...set.annotations[0], label: "place" });
  });

  it("removes a span by its index", () => {
    expect(withoutAnnotation(set, 0).annotations).toEqual([set.annotations[1]]);
  });

  it("tells an unchanged set from an edited one", () => {
    expect(sameAnnotations(set, { ...set, annotations: set.annotations.map((annotation) => ({ ...annotation })) })).toBe(true);
    expect(sameAnnotations(set, withLabel(set, 1, "person"))).toBe(false);
    // Relabelling back makes it unchanged again: Confirm, not Submit changes.
    expect(sameAnnotations(set, withLabel(withLabel(set, 1, "person"), 1, "place"))).toBe(true);
    expect(sameAnnotations(set, withoutAnnotation(set, 1))).toBe(false);
  });
});

describe("the server's problems with an edited set", () => {
  it("are read by annotation index, and for the set as a whole", () => {
    const problems = answerProblems(refusal([
      { index: 1, reason: "Unknown label." },
      { index: 1, reason: "The quote does not occur at the supplied offsets in the segment." },
      { index: null, reason: "At most 50 annotations." },
      "A plain response reason.",
    ]));
    expect([...problems.byIndex]).toEqual([[1, ["Unknown label.", "The quote does not occur at the supplied offsets in the segment."]]]);
    expect(problems.general).toEqual(["At most 50 annotations."]);
  });

  it("are none for any other error", () => {
    expect(answerProblems({ kind: "serverUnreachable" }).byIndex.size).toBe(0);
  });
});
