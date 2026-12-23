import { describe, expect, it } from "vitest";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import { annotationSetSides, changedTextFields, definitionFieldText } from "./textFields";

const change = (kind: ItemChange["kind"], changedFields: readonly string[] | null): ItemChange => ({
  kind,
  itemId: "item-1",
  change: "modified",
  name: "Fictional item",
  oldReference: "item-1@old",
  newReference: "item-1@new",
  triples: null,
  changedFields,
  librarySource: null,
});

describe("changedTextFields", () => {
  it("names the changed text fields of prompts, skills and artifacts only", () => {
    expect(changedTextFields(change("prompt", ["name", "text"]))).toEqual(["text"]);
    expect(changedTextFields(change("skill", ["body", "files", "description"]))).toEqual(["description", "body"]);
    expect(changedTextFields(change("step", ["definition"]))).toEqual([]);
    expect(changedTextFields(change("artifact", null))).toEqual([]);
  });
});

describe("definitionFieldText", () => {
  it("reads strings as they are, other JSON in the readable layout, and missing versions as empty", () => {
    expect(definitionFieldText({ text: "Mark the offices." }, "text")).toBe("Mark the offices.");
    expect(definitionFieldText({ content: { labels: ["Office"] } }, "content")).toBe('{\n  "labels": ["Office"]\n}');
    expect(definitionFieldText(null, "text")).toBe("");
  });
});

describe("annotationSetSides", () => {
  // Spec: #239 and Sol r1: a changed annotation set shows the version before and after, so a removed span or a changed
  // label is seen; an added or removed set shows its one version. Fictional labels.
  const set = (label: string) => ({
    schema: "dmw-annotation-set/1",
    content: { spans: [{ start: 0, end: 5, label }] },
  });

  it("shows a changed set before and after, in that order", () => {
    expect(annotationSetSides(set("Monk"), set("Abbot"))).toEqual([
      ["before", set("Monk")],
      ["after", set("Abbot")],
    ]);
  });

  it("shows an added or removed set alone", () => {
    expect(annotationSetSides(null, set("Abbot"))).toEqual([[null, set("Abbot")]]);
    expect(annotationSetSides(set("Monk"), null)).toEqual([[null, set("Monk")]]);
  });
});
