// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import ReasonedChangeForm from "./ReasonedChangeForm";

let container: HTMLDivElement;
let root: Root;
const onSave = vi.fn<(draft: string, reason: string) => Promise<void>>();

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  onSave.mockReset();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => {
    await Promise.resolve();
    root.render(createElement(ReasonedChangeForm<string>, {
      value: "fictional value",
      mayChange: true,
      onSave,
      children: (value: string) => createElement("p", { id: "value" }, value),
    }));
  });
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

const button = (name: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === name);
const click = (name: string) => act(async () => { await Promise.resolve(); button(name)?.click(); });
const typeReason = (text: string) =>
  act(async () => {
    await Promise.resolve();
    const field = container.querySelector("textarea");
    if (field === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field, text);
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });

describe("ReasonedChangeForm", () => {
  it("cancels an edit that was never sent", async () => {
    await click(i18n.t("common.settings.edit"));
    await click(i18n.t("common.cancel"));
    expect(button(i18n.t("common.settings.edit"))).toBeDefined();
  });

  it("closes after a save, and opens again for the next change", async () => {
    onSave.mockResolvedValue(undefined);
    await click(i18n.t("common.settings.edit"));
    await typeReason("  A fictional reason.  ");
    await act(async () => { await Promise.resolve(); container.querySelector("form")?.requestSubmit(); });
    await act(async () => { await Promise.resolve(); });

    expect(onSave).toHaveBeenCalledWith("fictional value", "A fictional reason.");
    expect(container.querySelector("textarea")).toBeNull();
    await click(i18n.t("common.settings.edit"));
    expect(container.querySelector("textarea")).not.toBeNull();
  });
});
