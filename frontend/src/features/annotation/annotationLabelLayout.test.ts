import { describe, expect, it } from "vitest";
import { getAnnotationLabelDisplayName } from "./annotationLabelLayout";

// A fictional label font: 6 px a character.
const measure = (text: string) => text.length * 6;

describe("annotation label shortening", () => {
  // Spec: #209 5.1: every bar's label is shortened the one way, to the bar it sits on; a wrapped span's short
  // continuation line gets a short label, not the whole quote's.
  it("fits each rendered line's label to that line's bar", () => {
    const value = "the abbey of Mill Abbey";
    expect(getAnnotationLabelDisplayName("Institution", value, { width: 120, measure })).toBe("Institution");
    expect(getAnnotationLabelDisplayName("Institution", value, { width: 40, measure })).toBe("Inst");
    expect(getAnnotationLabelDisplayName("#12 benefice valuation", value, { width: 40, measure })).toBe("#12");
  });
});
