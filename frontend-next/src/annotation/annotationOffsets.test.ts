import { expect, test } from "vitest";
import { codePointToCodeUnit, codeUnitToCodePoint } from "./annotationOffsets";

test("exact offsets round-trip across astral symbols and combining marks", () => {
  const text = "A😀e\u0301B";
  const units = [0, 1, 3, 4, 5, 6];
  units.forEach((unit, point) => {
    expect(codePointToCodeUnit(text, point)).toBe(unit);
    expect(codeUnitToCodePoint(text, unit)).toBe(point);
  });
  expect(text.slice(codePointToCodeUnit(text, 1)!, codePointToCodeUnit(text, 2)!)).toBe("😀");
  expect(codeUnitToCodePoint(text, 2)).toBeNull();
});

test("invalid offsets stay unplaced rather than clamping to another source span", () => {
  for (const offset of [-1, 0.5, NaN, Infinity, 100]) {
    expect(codePointToCodeUnit("A😀", offset)).toBeNull();
    expect(codeUnitToCodePoint("A😀", offset)).toBeNull();
  }
  expect(codePointToCodeUnit("", 0)).toBe(0);
  expect(codeUnitToCodePoint("", 0)).toBe(0);
});
