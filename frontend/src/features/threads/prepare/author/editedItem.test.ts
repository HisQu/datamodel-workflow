import { expect, it } from "vitest";
import { formatEditedItem, parseEditedItem } from "./editedItem";

const TERM = "https://example.invalid/fictional#Letter";

it("names an item at its version, or a term in the module version its edits go into, and reads both back", () => {
  expect(formatEditedItem({ kind: "item", reference: "step-1@a" })).toBe("step-1@a");
  expect(formatEditedItem({ kind: "term", module: "module-1@b", iri: TERM })).toBe(`module-1@b#${TERM}`);
  expect(parseEditedItem("step-1@a")).toEqual({ kind: "item", reference: "step-1@a" });
  expect(parseEditedItem(`module-1@b#${TERM}`)).toEqual({ kind: "term", module: "module-1@b", iri: TERM });
});

it("names nothing without an exact version or with a fragment that is no IRI", () => {
  expect(parseEditedItem("step-1")).toBeNull();
  expect(parseEditedItem("module-1@b#body/1")).toBeNull();
});
