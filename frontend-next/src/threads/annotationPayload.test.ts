import { describe, expect, it } from "vitest";
import { annotationDraft, annotationSections, codepointOffset, utf16Offset } from "./annotationPayload";
import { inputResult } from "./threadTypes";
import { recording, target } from "./threadFixtures.testSupport";

describe("frozen annotation and result bindings", () => {
  it("maps source sections and Unicode codepoint offsets without changing stored positions", () => {
    const document = { project_id: "project", corpus_id: "corpus", document_id: "doc", revision: "r1", text_sha256: "text" };
    const draft = { header: [{ type: "Person", value: "Ada", start: 2, end: 5 }], subentries: [[]] };
    const source = { document, source_id: "source", text: "😀 Ada\nBerlin", segments: [ { document, segment_id: "header", start: 0, end: 5 }, { document, segment_id: "subentry-1", start: 6, end: 12 } ] };
    expect(annotationSections(draft, source).map(section => section.text)).toEqual(["😀 Ada", "Berlin"]);
    expect(utf16Offset("😀 Ada", 2)).toBe(3);
    expect(codepointOffset("😀 Ada", 3)).toBe(2);
    expect(draft.header[0].start).toBe(2);
    expect(annotationDraft({ header: [{ type: "Person", value: 123 }], subentries: [] })).toBeUndefined();
  });

  it("resolves exact recorded inputs and preserves producer origins", () => {
    expect(inputResult(recording, "review-model", "target")).toBe(target);
    const bound = { ...recording, prepared: { ...recording.prepared, bound_inputs: { "external.prior": target }, steps: [{ id: "review-model", kind: "review", inputs: { target: "external.prior" } }] } };
    expect(inputResult(bound, "review-model", "target")?.reference.origin).toEqual(target.reference.origin);
    expect(inputResult(bound, "review-model", "missing")).toBeUndefined();
  });
});
