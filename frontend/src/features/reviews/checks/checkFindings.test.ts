import { describe, expect, it } from "vitest";
import type { ItemChange, ShapeViolation } from "../../../api/content/reviewDecoders";
import { findingFocus, itemVersionReference, unnamedItemVersions, withItemNames } from "./checkFindings";

// Spec: reviews.md R-3. A process shapes violation is about an item version, whose IRI ends
// in a hash: the review names it by its item, as the page lists the item.
describe("withItemNames", () => {
  const itemId = "01a1890c-c4ba-7024-b2a1-f253ca766493";
  const focus = `<https://dmw.example.invalid/id/items/${itemId}/versions/fbe7b4b6d98c12fe4b58b4814f87e5eb44404bb0>`;
  const violation: ShapeViolation = {
    checkId: "shapes@1",
    checkTitle: "Fictional shapes",
    finding: { message: "PS-1", severity: "violation", focus, rule: null },
  };
  const item = { itemId, name: "Fiktive Briefvorlage" } as ItemChange;

  it("names a touched item's version by the item and leaves other terms as they are", () => {
    const labels = withItemNames({}, [item], [violation]);

    expect(findingFocus(focus, labels)).toMatchObject({ kind: "term", name: "Fiktive Briefvorlage" });
    expect(findingFocus("<https://dmw.example.invalid/terms/Monk>", labels)).toMatchObject({
      kind: "term",
      name: "Monk",
    });
  });
});

// Spec: Sol R3 S7, IM-RULES: a violation on an item the change does not touch is named by the
// item name cache; these are the references it reads.
describe("unnamedItemVersions", () => {
  it("lists the item versions the review's items do not name, as references", () => {
    const untouched = "01a1890c-9795-724a-85bd-1f1002477d10";
    const iri = `https://dmw.example.invalid/id/items/${untouched}/versions/88e736fb`;
    const old: ShapeViolation = {
      checkId: "shapes@1",
      checkTitle: "Fictional shapes",
      finding: { message: "PS-1", severity: "violation", focus: `<${iri}>`, rule: null },
    };
    const touched = { itemId: "01a1890c-c4ba-7024-b2a1-f253ca766493", name: "Fiktive Briefvorlage" } as ItemChange;

    expect(itemVersionReference(`<${iri}>`)).toBe(`${untouched}@88e736fb`);
    expect(unnamedItemVersions([touched], [old])).toEqual([{ iri, reference: `${untouched}@88e736fb` }]);
    expect(unnamedItemVersions([{ ...touched, itemId: untouched }], [old])).toEqual([]);
  });
});
