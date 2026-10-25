// @vitest-environment happy-dom
import { act, createElement, useEffect, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { readSegment } from "../../../api/content/sourcesApi";
import EntriesSection from "./EntriesSection";
import { searchEntries } from "./searchEntries";
import type { ThreadSubject } from "./StartThreadDialog";

vi.mock("./searchEntries", () => ({ searchEntries: vi.fn() }));
vi.mock("../../../api/content/sourcesApi", () => ({ readSegment: vi.fn() }));
const corpusVersion = { collectionId: "corpus", commit: "commit" };
const first: ThreadSubject = { document: { documentId: "a", version: "v1" }, label: "Alpha" };
let host: HTMLDivElement;
let root: Root;
let selected: readonly ThreadSubject[];

function Harness() {
  const [entries, setEntries] = useState<readonly ThreadSubject[]>([first]);
  useEffect(() => { selected = entries; }, [entries]);
  return createElement(EntriesSection, { entries, corpusVersion, onChange: setEntries });
}
async function click(text: string, index = 0) {
  const buttons = [...host.querySelectorAll("button")].filter((button) => button.textContent === text);
  await act(async () => { await Promise.resolve(); buttons[index]?.click(); });
}
async function input(index: number, value: string) {
  const control = host.querySelectorAll("input")[index];
  if (control === undefined) throw new Error("Missing input");
  await act(async () => { await Promise.resolve();
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(control, value);
    control.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(searchEntries).mockResolvedValue({ corpusVersion, totalDocumentCount: 1, documents: [{ ref: { documentId: "b", version: "v1" }, key: "Beta" }] });
  vi.mocked(readSegment).mockResolvedValue({ reference: "b@v1#part.1", segmentType: "part", text: "Fictional" });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => { await Promise.resolve(); root.render(createElement(Harness)); });
});
afterEach(async () => { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); vi.clearAllMocks(); });

it("renders the subject and adds, reorders and removes another entry", async () => {
  expect(host.textContent).toContain("1. Alpha");
  expect(host.textContent).toContain("Entries (1)");
  await click("Add entry");
  expect(selected.map((entry) => entry.label)).toEqual(["Alpha", "Beta"]);
  await click("Move up", 1);
  expect(selected.map((entry) => entry.label)).toEqual(["Beta", "Alpha"]);
  await click("Remove", 0);
  expect(selected).toEqual([first]);
});

it("searches the bound corpus and resolves an optional segment path", async () => {
  await input(0, "Beta");
  await click("Search");
  expect(searchEntries).toHaveBeenLastCalledWith(corpusVersion, "Beta", expect.any(AbortSignal), 0);
  await input(1, "part.1");
  await click("Add entry");
  expect(readSegment).toHaveBeenCalledWith({ documentId: "b", version: "v1" }, "part.1");
  expect(selected[1]?.segmentPath).toBe("part.1");
});

it("explains duplicates and refuses invalid segment paths", async () => {
  await click("Add entry");
  await click("Add entry");
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("already selected");
  expect(selected).toHaveLength(2);
  await click("Remove", 1);
  vi.mocked(readSegment).mockRejectedValueOnce(new Error("Missing segment"));
  await input(1, "part.99");
  await click("Add entry");
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("could not be resolved");
  expect(selected).toHaveLength(1);
});
