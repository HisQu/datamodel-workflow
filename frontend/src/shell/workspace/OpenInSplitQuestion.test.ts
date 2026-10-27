// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import OpenInSplitQuestion from "./OpenInSplitQuestion";

let host: HTMLDivElement;
let root: Root;
const answer = { split: vi.fn(), single: vi.fn(), cancel: vi.fn() };

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => { await Promise.resolve(); root.render(createElement(OpenInSplitQuestion, { answer })); });
});
afterEach(async () => { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); vi.clearAllMocks(); });

const dialog = () => document.querySelector("[role=dialog]") as HTMLElement;
const button = (name: string) => [...dialog().querySelectorAll("button")].find((candidate) => (candidate.getAttribute("aria-label") ?? candidate.textContent) === name);

// Spec: F42 (superseding F31's ×): "Open here" and "Open beside" say what they do; ×, Escape and a click outside cancel.
it("opens here or beside by its two buttons, and ×, Escape and a click outside cancel", async () => {
  expect(dialog().textContent).not.toContain("×");
  await act(async () => { await Promise.resolve(); button("Open beside")?.click(); });
  expect(answer.split).toHaveBeenCalledOnce();
  await act(async () => { await Promise.resolve(); button("Open here")?.click(); });
  expect(answer.single).toHaveBeenCalledOnce();
  await act(async () => { await Promise.resolve(); button("Close")?.click(); });
  await act(async () => { await Promise.resolve(); dialog().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); });
  const overlay = dialog().parentElement as HTMLElement;
  await act(async () => { await Promise.resolve(); overlay.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })); });
  expect(answer.cancel).toHaveBeenCalledTimes(3);
  expect(answer.split).toHaveBeenCalledOnce();
  expect(answer.single).toHaveBeenCalledOnce();
});
