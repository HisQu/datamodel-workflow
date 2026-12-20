// @vitest-environment happy-dom
import { act, createElement, useEffect, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { markEditableSurface } from "../../../ui/content/source/monaco/editableSurface";
import JsonContentEditor from "./JsonContentEditor";

// A stand-in for Monaco: its editable element has the textbox role, as Monaco's has.
vi.mock("../../../ui/content/source/monaco/MonacoSource", () => ({
  default: function FakeMonaco({
    value,
    onChange,
    errorId,
  }: {
    value: string;
    onChange?: (value: string) => void;
    errorId?: string;
  }) {
    const node = useRef<HTMLDivElement>(null);
    useEffect(() => {
      markEditableSurface(node.current, errorId);
    }, [errorId]);
    return createElement(
      "div",
      { ref: node },
      createElement("textarea", {
        role: "textbox",
        value,
        onChange: (event: { target: { value: string } }) => onChange?.(event.target.value),
      }),
    );
  },
}));

let container: HTMLDivElement;
let root: Root;
const act0 = (action: () => void) =>
  act(async () => {
    await Promise.resolve();
    action();
  });
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act0(() => {
    root.unmount();
  });
  container.remove();
});

/** Types `text` into the textbox, as React sees an input. */
async function type(textbox: HTMLTextAreaElement, text: string) {
  await act0(() => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(textbox, text);
    textbox.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

describe("JsonContentEditor", () => {
  // Spec: the form blocks a save and "Ask the agent" while the JSON does not parse (25 Nov audit A2-10, Sol review):
  // it hears when the text stops parsing and when it parses again.
  it("marks the editor invalid and describes why, keeps the draft, tells the form, and clears it once the JSON parses", async () => {
    const onChange = vi.fn();
    const onInvalidChange = vi.fn();
    await act0(() => {
      root.render(createElement(JsonContentEditor, { value: { name: "Fictional" }, onChange, onInvalidChange }));
    });
    const textbox = await vi.waitFor(() => {
      const found = container.querySelector<HTMLTextAreaElement>('[role="textbox"]');
      expect(found).not.toBeNull();
      return found as HTMLTextAreaElement;
    });

    await type(textbox, '{"name": ');
    expect(onChange).not.toHaveBeenCalled();
    expect(onInvalidChange).toHaveBeenLastCalledWith(true);
    expect(textbox.value).toBe('{"name": ');
    expect(textbox.getAttribute("aria-invalid")).toBe("true");
    const message = document.getElementById(textbox.getAttribute("aria-describedby") ?? "");
    expect(message?.textContent).toBe(i18n.t("authoring.artifact.jsonInvalid"));
    expect(message?.getAttribute("role")).toBe("alert");

    await type(textbox, '{"name": "Other"}');
    expect(onChange).toHaveBeenLastCalledWith({ name: "Other" });
    expect(onInvalidChange).toHaveBeenLastCalledWith(false);
    expect(textbox.hasAttribute("aria-invalid")).toBe(false);
    expect(textbox.hasAttribute("aria-describedby")).toBe(false);
    expect(container.querySelector('[role="alert"]')).toBeNull();
  });
});
