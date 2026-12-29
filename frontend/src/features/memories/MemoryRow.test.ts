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
    root.render(
      createElement(MemoryRow, {
        projectId: "project-a",
        memory: shown,
        onChanged: () => undefined,
      }),
    );
    await Promise.resolve();
  });
const labels = () => [...host.querySelectorAll("button")].map((control) => control.textContent);

it("gives each missing passage its own plain line, beside its wording, its Run and what is left to do", async () => {
  const complaints = vi.spyOn(console, "error");
  await show(memory);
  expect(complaints, "two rows of one key").not.toHaveBeenCalled();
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

it("says why a Confirm was refused for a missing passage, and has no list read again", async () => {
  const problem = { type: "", title: "", status: 422, detail: "", instance: "", code: "invalid_value", requestId: "" };
  api.changeMemory.mockRejectedValue(
    new UiErrorException({ kind: "problem", problem: { ...problem, details: { reason: "passages_unavailable" } } }),
  );
  const readAgain = vi.fn();
  const stop = onMemoriesChanged(readAgain);
  await show({ ...memory, mayConfirm: true });
  await act(async () => {
    [...host.querySelectorAll("button")].find((control) => control.textContent === "Confirm")?.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  stop();
  expect(host.querySelector("[role=alert]")?.textContent).toContain("Some passages are unavailable");
  expect(labels()).toEqual(["Edit", "Confirm", "Discard", "Delete"]);
  expect(readAgain).not.toHaveBeenCalled();
});
