import { expect, it } from "vitest";
import type { DocumentAnnotationSet } from "../../../../api/content/documentAnnotationsApi";
import type { DocumentResult } from "../../../../api/knowledgeData/lensDecoders";
import type { AnnotationSet } from "../../../../api/threads/liveMessages";
import { addedToDocument } from "./addedItems";

const DOCUMENT = "fictional-document@1111111111111111111111111111111111111111";
const set: AnnotationSet = {
  output_kind: "annotations",
  document: DOCUMENT,
  label_list: "fictional-labels@2222222222222222222222222222222222222222",
  annotations: [],
};
const contentSet = (reference: string, state: "merged" | "proposed"): DocumentAnnotationSet => ({
  reference,
  name: "Annotations of a fictional entry",
  state,
  changeSetId: state === "merged" ? null : "change-set",
  origin: state === "merged" ? [] : ["thread#4"],
  annotationSet: set,
});
const result = (
  source: string,
  kind: "annotations" | "instance_data",
  state: DocumentResult["state"],
): DocumentResult => ({
  source,
  iri: `https://example.invalid/${source}`,
  state,
  kind,
  document: DOCUMENT,
  labelList: kind === "annotations" ? set.label_list : null,
  statements: 2,
  generation: "human_review",
  recordedAt: "2026-10-28T09:00:00Z",
  review: null,
  subject: null,
  processSchema: null,
  madeBy: "fictional-person",
  documents: [],
  runTitle: null,
  annotationSet: kind === "annotations" ? set : null,
});

it("puts annotations of both owners before statements, accepted first, each opening where it is decided", () => {
  // Spec: F84 D-02, §9: annotations first, then statements, each with its state; a merged
  // content set counts as accepted; a proposal opens its review, a result its own page.
  const added = addedToDocument(
    [contentSet("proposed@1", "proposed"), contentSet("merged@1", "merged")],
    [
      result("t#9", "annotations", "proposed"),
      result("t#7", "instance_data", "superseded"),
      result("t#5", "instance_data", "accepted"),
      result("t#3", "annotations", "accepted"),
    ],
  );

  expect(added.annotations.map((item) => [item.key, item.state, item.target.kind])).toEqual([
    ["merged@1", "accepted", "item"],
    ["t#3", "accepted", "result"],
    ["proposed@1", "proposed", "review"],
    ["t#9", "proposed", "result"],
  ]);
  expect(added.statements.map((item) => [item.source, item.state])).toEqual([
    ["t#5", "accepted"],
    ["t#7", "superseded"],
  ]);
});
