// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import i18n from "../../i18n";
import ModalShell from "./ModalShell";

function Harness() {
  const [open, setOpen] = useState(false);
  return createElement(
    "div",
    null,
    createElement("button", { type: "button", id: "opener", onClick: () => { setOpen(true); } }, "Open"),
    open
      ? createElement(
          ModalShell,
          {
            title: "Fictional dialog",
            subtitle: "What it is for",
            onClose: () => { setOpen(false); },
            children: [
              createElement("input", { key: "field", id: "first-field", "aria-label": "Name" }),
              createElement("button", { key: "save", type: "button", id: "last-button" }, "Save"),
            ],
          },
        )
      : null,
  );
}

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => { await Promise.resolve(); root.render(createElement(Harness)); });
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

const byId = (id: string) => document.getElementById(id);
const dialog = () => document.querySelector<HTMLElement>('[role="dialog"]');
const act0 = (action: () => void) => act(async () => { await Promise.resolve(); action(); });
const key = (target: Element | null, init: KeyboardEventInit) => act0(() => { target?.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, ...init })); });

describe("ModalShell", () => {
  it("moves focus in, makes the page behind inert, and gives focus back on close", async () => {
    byId("opener")?.focus();
    await act0(() => { byId("opener")?.click(); });
    expect(document.activeElement).toBe(dialog());
    expect(container.inert).toBe(true);
    expect(byId(dialog()?.getAttribute("aria-describedby") ?? "")?.textContent).toBe("What it is for");
    await key(dialog(), { key: "Escape" });
    expect(dialog()).toBeNull();
    expect(container.inert).toBe(false);
    expect(document.activeElement).toBe(byId("opener"));
  });

  it("keeps Tab inside the dialog", async () => {
    await act0(() => { byId("opener")?.click(); });
    byId("last-button")?.focus();
    await key(byId("last-button"), { key: "Tab" });
    // The close button in the header is the first control.
    expect(document.activeElement?.getAttribute("aria-label")).toBe(i18n.t("common.close"));
    await key(document.activeElement, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(byId("last-button"));
  });
});
