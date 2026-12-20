import { expect, it } from "vitest";
import { documentTargetOf, withDocumentTarget } from "./documentTarget";

it("reads back the representation and the statement it wrote, the statement key's '#' included", () => {
  const written = withDocumentTarget(new URLSearchParams("pane=model"), {
    shown: "statements",
    statement: "extraction:r1#4",
  });
  const read = documentTargetOf(new URLSearchParams(written.toString()));
  expect(read).toEqual({ shown: "statements", statement: "extraction:r1#4", set: null, span: null });
  expect(written.get("pane")).toBe("model");
});

it("reads back the annotation set and the span it wrote", () => {
  // Spec: document-view.md §1: a shared address reopens the representation and its chosen record, a span included.
  const written = withDocumentTarget(new URLSearchParams(), { shown: "annotations", set: "s1", span: "s1:7" });
  expect(documentTargetOf(written)).toEqual({ shown: "annotations", statement: null, set: "s1", span: "s1:7" });
  // removes what is set to null.
  expect(withDocumentTarget(new URLSearchParams("shown=annotations&set=s1"), { set: null }).toString()).toBe(
    "shown=annotations",
  );
});

it("reads an unknown representation as none", () => {
  expect(documentTargetOf(new URLSearchParams("shown=pictures")).shown).toBeNull();
});
