import { codepointToUtf16, utf16ToCodepoint } from "./offsets";

test("annotation spans round-trip across astral Unicode characters", () => {
  const text = "😀 Abardus";
  const start = 2;
  const end = 9;
  expect(text.slice(codepointToUtf16(text, start), codepointToUtf16(text, end))).toBe("Abardus");
  expect(utf16ToCodepoint(text, 3)).toBe(start);
  expect(utf16ToCodepoint(text, 10)).toBe(end);
  expect(utf16ToCodepoint(text, codepointToUtf16(text, end))).toBe(end);
});

test("rejects a UTF-16 boundary inside a surrogate pair", () => {
  expect(() => utf16ToCodepoint("😀 A", 1)).toThrow(RangeError);
  expect(() => codepointToUtf16("😀 A", 99)).toThrow(RangeError);
});
