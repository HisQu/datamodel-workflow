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

/**
 * One logical line (the audit's reasons, descriptions and change lines, 19 Nov) wraps on screen
 * as a text area does, but holds what an input field holds: no line break, and Enter submits.
 */
describe("one logical line that wraps", () => {
  function line(onChange: (value: string) => void, submitDisabled = false, onSubmit: () => void = () => undefined): HTMLTextAreaElement {
    act(() => {
      root.render(
        createElement("form", { onSubmit: (event: { preventDefault: () => void }) => { event.preventDefault(); onSubmit(); } },
          createElement(TextArea, { "aria-label": "Reason", rows: 1, singleLine: true, value: "", onChange: (event: { target: { value: string } }) => { onChange(event.target.value); } }),
          createElement("button", { type: "submit", disabled: submitDisabled }, "Send")),
      );
    });
    const area = container.querySelector("textarea");
    if (area === null) throw new Error("No text area");
    return area;
  }

  function enter(area: HTMLTextAreaElement): KeyboardEvent {
    const event = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true });
    act(() => { area.dispatchEvent(event); });
    return event;
  }

  it("holds a pasted line break as a space", () => {
    const onChange = vi.fn();
    const area = line(onChange);
    act(() => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(area, "Der Satz bricht\r\num.\nWeiter.");
      area.dispatchEvent(new Event("input", { bubbles: true }));
    });
    expect(onChange).toHaveBeenLastCalledWith("Der Satz bricht um. Weiter.");
  });

  it("submits its form on Enter and adds no line break", () => {
    const onSubmit = vi.fn();
    const event = enter(line(() => undefined, false, onSubmit));
    expect(onSubmit).toHaveBeenCalledOnce();
    expect(event.defaultPrevented).toBe(true);
  });

  it("submits nothing on Enter while the form's button is disabled, as an input field", () => {
    const onSubmit = vi.fn();
    const event = enter(line(() => undefined, true, onSubmit));
    expect(onSubmit).not.toHaveBeenCalled();
    expect(event.defaultPrevented).toBe(true);
  });
});
