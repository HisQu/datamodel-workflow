// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import ReasonedChangeForm from "./ReasonedChangeForm";

let container: HTMLDivElement;
let root: Root;
const onSave = vi.fn<(draft: string, reason: string) => Promise<void>>();

/** The fields: one text input, editable when the form passes `onChange`. */
const field = (value: string, onChange?: (value: string) => void) =>
  createElement("input", { "aria-label": "Fictional setting", value, readOnly: onChange === undefined, onChange: (event: { target: { value: string } }) => { onChange?.(event.target.value); } });

const show = (mayChange: boolean) =>
  act(async () => {
    await Promise.resolve();
    root.render(createElement(ReasonedChangeForm<string>, { value: "fictional value", mayChange, onSave, children: field }));
  });

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  onSave.mockReset();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

const input = () => container.querySelector<HTMLInputElement>("input");
const change = (text: string) =>
  act(async () => {
    const element = input();
    if (element === null) return;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(element, text);
    element.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
const button = (name: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === name);
const click = (name: string) => act(async () => { await Promise.resolve(); button(name)?.click(); });
const typeReason = (text: string) =>
  act(async () => {
    await Promise.resolve();
    const reason = container.querySelector("textarea");
    if (reason === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(reason, text);
    reason.dispatchEvent(new Event("input", { bubbles: true }));
  });

// Spec: accounts.md ST-1 (a change needs a reason) and Sol critique C7: changing a field starts
// the draft with its reason step; there is no separate Edit.
describe("ReasonedChangeForm", () => {
  it("starts the draft with its reason once a field changes, and Cancel returns to the value", async () => {
    await show(true);
    expect(container.querySelector("textarea")).toBeNull();

    await change("fictional draft");
    expect(container.querySelector("textarea")).not.toBeNull();
    await click(i18n.t("common.cancel"));

    expect(container.querySelector("textarea")).toBeNull();
    expect(input()?.value).toBe("fictional value");
  });

  it("saves the draft with its reason, then closes", async () => {
    onSave.mockResolvedValue(undefined);
    await show(true);
    await change("fictional draft");
    await typeReason("  A fictional reason.  ");
    await act(async () => { await Promise.resolve(); container.querySelector("form")?.requestSubmit(); });
    await act(async () => { await Promise.resolve(); });

    expect(onSave).toHaveBeenCalledWith("fictional draft", "A fictional reason.");
    expect(container.querySelector("textarea")).toBeNull();
  });

  it("leaves the fields read-only for whoever may not change them", async () => {
    await show(false);
    expect(input()?.readOnly).toBe(true);
  });
});
