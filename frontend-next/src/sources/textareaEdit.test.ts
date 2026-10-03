import { AmbiguousLineEndingsError, applyTextareaEdit, textareaProjection } from "./textareaEdit";

test("two distant edits preserve mixed CRLF, LF, and lone CR", () => {
  const original = "Petcr\r\nfirst\nsecond\rthird";
  const first = applyTextareaEdit(original, "Peter\nfirst\nsecond\nthird");
  expect(first).toBe("Peter\r\nfirst\nsecond\rthird");
  const second = applyTextareaEdit(first, "Peter\nfirst\nsecond\nThird");
  expect(second).toBe("Peter\r\nfirst\nsecond\rThird");
});

test("new line insertion follows the nearest existing line ending", () => {
  expect(applyTextareaEdit("alpha\r\nbeta\ngamma", "alpha\nbeta\nnew\ngamma"))
    .toBe("alpha\r\nbeta\nnew\ngamma");
  expect(applyTextareaEdit("alpha\r\nbeta", "alpha\nnew\nbeta"))
    .toBe("alpha\r\nnew\r\nbeta");
  expect(applyTextareaEdit("alpha", "alpha\nnew")).toBe("alpha\nnew");
});

test("lone CR is projected and preserved outside the edit", () => {
  expect(textareaProjection("a\rb\r\nc\nd").value).toBe("a\nb\nc\nd");
  expect(applyTextareaEdit("a\rb\r\nc\nd", "a\nB\nc\nd")).toBe("a\rB\r\nc\nd");
});

test("emoji and sequential composing character edits keep surrounding raw text", () => {
  const first = applyTextareaEdit("A😀\r\nZ", "A😃\nZ");
  expect(first).toBe("A😃\r\nZ");
  const second = applyTextareaEdit(first, "Aé😃\nZ");
  expect(second).toBe("Aé😃\r\nZ");
  const third = applyTextareaEdit(second, "Ae\u0301😃\nZ");
  expect(third).toBe("Ae\u0301😃\r\nZ");
});

test("an invisible normalization request leaves exact raw text alone", () => {
  expect(applyTextareaEdit("a\r\nb\rc\nd", "a\nb\nc\nd")).toBe("a\r\nb\rc\nd");
  expect(() => applyTextareaEdit("a", "a\r")).toThrow();
});

test("one broad replacement across mixed line endings fails closed", () => {
  expect(() => applyTextareaEdit("a\r\nb\nc\rd", "A\nb\nc\nD"))
    .toThrow(AmbiguousLineEndingsError);
});
