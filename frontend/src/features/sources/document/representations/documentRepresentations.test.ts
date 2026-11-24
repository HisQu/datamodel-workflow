import { describe, expect, it } from "vitest";
import { availableRepresentations, openingRepresentation } from "./documentRepresentations";

describe("the representation a document opens with", () => {
  it("is statements where there are any, else annotations, else the text on its own", () => {
    expect(openingRepresentation(["statements", "annotations"], null, null)).toBe("statements");
    expect(openingRepresentation(["annotations", "questions"], null, null)).toBe("annotations");
    expect(openingRepresentation([], null, null)).toBeNull();
    expect(openingRepresentation(["questions"], null, null)).toBeNull();
  });

  it("is the remembered choice where this document has it", () => {
    expect(openingRepresentation(["statements", "annotations"], null, "annotations")).toBe("annotations");
  });

  it("falls back to the rule where the remembered choice is missing on this document", () => {
    expect(openingRepresentation(["statements"], null, "questions")).toBe("statements");
  });

  it("is the one a shared address names, before the remembered one", () => {
    expect(openingRepresentation(["statements", "annotations"], "statements", "annotations")).toBe("statements");
  });
});

it("lists what a document has in one fixed order", () => {
  expect(availableRepresentations({ questions: true, annotations: true, statements: false })).toEqual(["annotations", "questions"]);
});
