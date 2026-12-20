// @vitest-environment happy-dom
// Spec (the owner, 15 Dec: "This only lets you select once?!"; "so we have basiaclly a scolection of comments"): a
// reader's comments, marked in the text or general, each with its own kind, are all kept and sent to the lead at once,
// even as another save runs.
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import i18n from "../../../i18n";
import MissingEntries from "./MissingEntries";
import { useReaderComments, type ReaderComments } from "./useReaderComments";

const api = vi.hoisted(() => ({
  putReading: vi.fn().mockResolvedValue(undefined),
  sendMissingItems: vi.fn().mockResolvedValue({ annotator: "rita", stagedAt: "2026-12-15T10:00:00Z" }),
}));
vi.mock("../../../api/knowledgeData/readingRoundsApi", () => ({
  putReading: api.putReading,
  sendMissingItems: api.sendMissingItems,
  withdrawMissingItems: vi.fn(),
}));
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
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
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

const round = { roundId: "round", projectId: "project", documents: [] } as Partial<ReadingRound> as ReadingRound;
const slots = {
  listName: "Kinds",
  labels: new Map([
    ["o2", "O2"],
    ["o4", "O4"],
  ]),
  descriptions: new Map(),
  guidelines: new Map(),
  terms: new Map(),
  options: [],
};
let comments: ReaderComments | null = null;

function Reader({ onSent, onComments }: { onSent: () => void; onComments: (shown: ReaderComments) => void }) {
  const own = useReaderComments(round, 1, [], slots);
  useEffect(() => {
    onComments(own);
  });
  return createElement(MissingEntries, { round, item: 1, slots, comments: own, sent: null, reruns: [], onSent });
}

async function show(onSent = vi.fn()): Promise<void> {
  const onComments = (shown: ReaderComments) => {
    comments = shown;
  };
  await act(async () => {
    root.render(createElement(Reader, { onSent, onComments }));
    await Promise.resolve();
  });
}

it("sends several general comments, each with its own kind", async () => {
  const onSent = vi.fn();
  await show(onSent);
  await act(async () => {
    button("Add a general comment")?.click();
    await Promise.resolve();
  });
  await write(0, "His office is missing.", "o2");
  await act(async () => {
    button("Add a general comment")?.click();
    await Promise.resolve();
  });
  await write(1, "The place is wrong.", "o4");
  // The click that sends leaves the text field, whose save starts first: the send still goes.
  await act(async () => {
    container.querySelectorAll("textarea")[1]?.dispatchEvent(new FocusEvent("focusout", { bubbles: true }));
    button("Send to the lead")?.click();
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(api.putReading).toHaveBeenLastCalledWith(
    "round",
    1,
    [
      { description: "His office is missing.", quote: "", place: null, slotType: "o2" },
      { description: "The place is wrong.", quote: "", place: null, slotType: "o4" },
    ],
    0,
  );
  expect(api.sendMissingItems).toHaveBeenCalledWith("round", 1);
  expect(onSent).toHaveBeenCalled();
});

it("keeps a comment marked in the text while the one before it is saved, and shows it in the text from the list", async () => {
  let release: () => void = () => undefined;
  api.putReading.mockImplementationOnce(
    () =>
      new Promise<void>((resolve) => {
        release = resolve;
      }),
  );
  await show();
  const office = { start: 8, end: 14, quote: "cleric", kind: "o2", note: "His office is missing." };
  const place = { start: 18, end: 27, quote: "Nirgendwo", kind: "o4", note: "The place is wrong." };
  await act(async () => {
    comments?.layer.onAdd(office);
    await Promise.resolve();
  });
  await act(async () => {
    comments?.layer.onAdd(place);
    await Promise.resolve();
  });
  await act(async () => {
    release();
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(api.putReading).toHaveBeenLastCalledWith(
    "round",
    1,
    [
      { description: office.note, quote: "cleric", place: { start: 8, end: 14 }, slotType: "o2" },
      { description: place.note, quote: "Nirgendwo", place: { start: 18, end: 27 }, slotType: "o4" },
    ],
    0,
  );
  expect(comments?.layer.comments.map(({ annotation }) => [annotation.start, annotation.label])).toEqual([
    [8, "o2"],
    [18, "o4"],
  ]);
  await act(async () => {
    button("Nirgendwo")?.click();
    await Promise.resolve();
  });
  expect(comments?.layer.chosen).toBe(1);
});
