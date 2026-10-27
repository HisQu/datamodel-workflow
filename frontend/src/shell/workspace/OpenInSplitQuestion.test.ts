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

// Spec: F31, I-5: with the split closed, "Open in split view?" offers Yes and ×; × opens in the single view; outside or Escape cancels.
it("shows both choices: Yes splits, × opens here, Escape and a click outside cancel", async () => {
  expect(dialog().textContent).toContain("× opens it here instead");
  await act(async () => { await Promise.resolve(); button("Yes")?.click(); });
  expect(answer.split).toHaveBeenCalledOnce();
  await act(async () => { await Promise.resolve(); button("No, open it here")?.click(); });
  expect(answer.single).toHaveBeenCalledOnce();
  await act(async () => { await Promise.resolve(); dialog().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); });
  const overlay = dialog().parentElement as HTMLElement;
  await act(async () => { await Promise.resolve(); overlay.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })); });
  expect(answer.cancel).toHaveBeenCalledTimes(2);
  expect(answer.single).toHaveBeenCalledOnce();
});
