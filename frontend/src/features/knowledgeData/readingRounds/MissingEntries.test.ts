// @vitest-environment happy-dom
// Spec (the owner, 15 Dec: "This only lets you select once?!"; "the reader can mark many at once by
// describing them in a text field and select a type of error they identified for each"): a reader writes
// several entries, each with its own kind, and sends them all to the lead at once, even as a field's save runs.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import i18n from "../../../i18n";
import MissingEntries from "./MissingEntries";

const api = vi.hoisted(() => ({ putReading: vi.fn().mockResolvedValue(undefined), sendMissingItems: vi.fn().mockResolvedValue({ annotator: "rita", stagedAt: "2026-12-15T10:00:00Z" }) }));
vi.mock("../../../api/knowledgeData/readingRoundsApi", () => ({ putReading: api.putReading, sendMissingItems: api.sendMissingItems, withdrawMissingItems: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ isActive: false }) }));
vi.mock("../abox/ABoxView", () => ({ default: () => null }));

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

const button = (text: string) => [...container.querySelectorAll("button")].find((found) => found.textContent === text);

async function write(index: number, text: string, kind: string): Promise<void> {
  const area = container.querySelectorAll("textarea")[index];
  const select = container.querySelectorAll("select")[index];
  if (area === undefined || select === undefined) throw new Error(`no entry ${String(index)}`);
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(area, text);
    area.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    select.value = kind;
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });
}

it("sends several entries, each with its own kind", async () => {
  const round = { roundId: "round", projectId: "project", documents: [] } as Partial<ReadingRound> as ReadingRound;
  const slots = { listName: "Kinds", labels: new Map([["o2", "O2"], ["o4", "O4"]]), descriptions: new Map(), examples: new Map(), options: [] };
  const onSent = vi.fn();
  await act(async () => {
    root.render(createElement(MissingEntries, { round, item: 1, slots, own: [], sent: null, reruns: [], selectedWords: () => "", onSent }));
    await Promise.resolve();
  });
  await write(0, "His office is missing.", "o2");
  await act(async () => { button("Add an entry")?.click(); await Promise.resolve(); });
  await write(1, "The place is wrong.", "o4");
  // The click that sends leaves the text field, whose save starts first: the send still goes.
  await act(async () => {
    container.querySelectorAll("textarea")[1]?.dispatchEvent(new FocusEvent("focusout", { bubbles: true }));
    button("Send to the lead")?.click();
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(api.putReading).toHaveBeenLastCalledWith("round", 1, [
    { description: "His office is missing.", quote: "", place: null, slotType: "o2" },
    { description: "The place is wrong.", quote: "", place: null, slotType: "o4" },
  ], 0);
  expect(api.sendMissingItems).toHaveBeenCalledWith("round", 1);
  expect(onSent).toHaveBeenCalled();
});
