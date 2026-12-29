// @vitest-environment happy-dom
// Spec: memory.md MEM-5, MEM-7: a memory stays its owner's, whichever of its passages are available. Fictional only.
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Memory } from "../../api/threads/memoriesApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import { onMemoriesChanged } from "./memoryEvents";
import MemoryRow from "./MemoryRow";

const api = vi.hoisted(() => ({ changeMemory: vi.fn() }));
vi.mock("../../api/threads/memoriesApi", () => api);
vi.mock("../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: ReactNode }) =>
    createElement("a", { href: route }, children),
}));

const memory = {
  memoryId: "01a15d66-5dbb-777c-925f-79bdd2ffe997",
  title: "Julian dates",
  note: "Convert on export.",
  reason: null,
  origin: "person",
  state: "proposed",
  lastUsedAt: null,
  useCount: 0,
  sources: [
    { entry: "run-1#2", passage: null },
    { entry: "run-1#2", passage: null },
    { entry: "run-3#4", passage: { threadTitle: "Own letters", text: "They follow the Julian calendar." } },
  ],
  mayChange: true,
  mayConfirm: false,
  mayDiscard: true,
  keptIn: "run-9",
} as unknown as Memory;

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  host = document.body.appendChild(document.createElement("div"));
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.unstubAllGlobals();
});
const show = (shown: Memory) =>
  act(async () => {
    root.render(createElement(MemoryRow, { projectId: "project-a", memory: shown, onChanged: () => undefined }));
    await Promise.resolve();
  });
const labels = () => [...host.querySelectorAll("button")].map((control) => control.textContent);

it("gives each missing passage its own plain line, beside its wording, its Run and what is left to do", async () => {
  const complaints = vi.spyOn(console, "error");
  await show(memory);
  // React names two rows of one key here: both are of one entry.
  expect(complaints).not.toHaveBeenCalled();
  expect([...host.querySelectorAll("li li")].map((row) => row.textContent)).toEqual([
    "Passage unavailable",
    "Passage unavailable",
    "They follow the Julian calendar. Own letters",
  ]);
  expect(host.querySelectorAll("q")).toHaveLength(1);
  expect([...host.querySelectorAll("a")].map((link) => link.getAttribute("href"))).toEqual([
    "/p/project-a/threads/run-9",
    "/p/project-a/threads/run-3",
  ]);
  expect(host.textContent).toContain("Convert on export.");
  expect(labels()).toEqual(["Edit", "Discard", "Delete"]);
});

it("has the lists read the memory again when its Confirm is refused for a missing passage", async () => {
  const details = { reason: "passages_unavailable" };
  const problem = { type: "", title: "", status: 422, detail: "", instance: "", requestId: "", details };
  api.changeMemory.mockRejectedValue(
    new UiErrorException({ kind: "problem", problem: { ...problem, code: "invalid_value" } }),
  );
  const readAgain = vi.fn();
  const stop = onMemoriesChanged(readAgain);
  await show({ ...memory, mayConfirm: true });
  await act(async () => {
    const confirm = [...host.querySelectorAll("button")].find((control) => control.textContent === "Confirm");
    confirm?.focus();
    confirm?.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  stop();
  // The list's new answer takes Confirm away: focus stays on the card.
  await show(memory);
  expect(labels()).toEqual(["Edit", "Discard", "Delete"]);
  expect(document.activeElement).toBe(host.querySelector("li"));
  expect(readAgain).toHaveBeenCalledTimes(1);
  expect(host.querySelector("[role=alert]")?.textContent).toContain("Some passages are unavailable");
});
