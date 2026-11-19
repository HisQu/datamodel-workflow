// @vitest-environment happy-dom
import { act, createElement, createRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import TextArea from "./TextArea";

/**
 * A text field fits what is typed into it (IM-RULES, Johannes 19 Nov): a text area opens at its
 * lines and grows with its text, so a person reads back all they wrote. Browsers that size it
 * themselves do so in CSS (`field-sizing`); in the others the text area grows to its text's height.
 */

let container: HTMLDivElement;
let root: Root;
let textHeight = 0;

beforeEach(() => {
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  // happy-dom lays nothing out: the text's height is what the test says it is.
  vi.spyOn(HTMLTextAreaElement.prototype, "scrollHeight", "get").mockImplementation(() => textHeight);
});
afterEach(() => {
  act(() => { root.unmount(); });
  container.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function show(value: string, ref?: React.Ref<HTMLTextAreaElement>): HTMLTextAreaElement {
  act(() => {
    root.render(createElement(TextArea, { "aria-label": "Note", rows: 2, value, ref, onChange: () => undefined }));
  });
  const area = container.querySelector("textarea");
  if (area === null) throw new Error("No text area");
  return area;
}

describe("a text area that fits its text", () => {
  it("grows to the height of its whole text where the browser can't size it itself", () => {
    vi.stubGlobal("CSS", { supports: () => false });
    textHeight = 40;
    show("Ein Satz.");
    textHeight = 120;
    const area = show("Ein Satz. Ein zweiter, längerer Satz. Und ein dritter, der die Zeile füllt.");
    expect(area.style.height).toBe("120px");
  });

  it("leaves the sizing to the browser where it sizes text areas itself", () => {
    vi.stubGlobal("CSS", { supports: (property: string, value: string) => property === "field-sizing" && value === "content" });
    textHeight = 120;
    expect(show("Ein Satz.").style.height).toBe("");
  });

  it("hands its text area to a ref, so a composer can focus it and set its caret", () => {
    const ref = createRef<HTMLTextAreaElement>();
    const area = show("", ref);
    expect(ref.current).toBe(area);
  });
});
