import { describe, expect, it } from "vitest";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import { changedTextFields, definitionFieldText } from "./textFields";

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
