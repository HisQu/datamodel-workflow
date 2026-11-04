// @vitest-environment happy-dom
// Spec: F164 (decided 14:30): a link to an entry of this Run lands keyboard focus on that entry and marks it, so
// something visibly happens, also when the same link is followed again (Sol r1 S2) and when the entry is read in
// only after the jump (S3); the entry an address opened the Run at is shown and marked but takes no focus from
// where the person is (S4).
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../../i18n";
import { ThreadLiveContext } from "../live/threadLiveContext";
import type { LiveConnectionState } from "../live/liveConnection";
import type { LiveThreadSnapshot, ThreadLiveClient } from "../live/threadLiveClient";
import { appendEntries, emptyThreadLog } from "../live/threadLog";
import { NO_PROGRESS } from "../live/turnProgress";
import { entryAnchor } from "./entryAnchors";
import EntryLog from "./EntryLog";
import { message, THREAD } from "./logFixtures";

vi.mock("./ThreadEntryView", () => ({
  default: ({ entry }: { entry: { number: number } }) => createElement("li", { id: entryAnchor(entry.number) }, `entry ${String(entry.number)}`),
}));

let host: HTMLDivElement;
let field: HTMLTextAreaElement;
let root: Root;
// The log has loaded, so its live socket is open; one state object, as the client keeps it between reads.
const OPEN: LiveConnectionState = { status: "open" };
const client = { loadEarlier: vi.fn(() => Promise.resolve()), connectionState: () => OPEN, subscribe: () => () => undefined } as unknown as ThreadLiveClient;

function live(first: number, last: number): LiveThreadSnapshot {
  const numbers = Array.from({ length: last - first + 1 }, (_, index) => first + index);
  return { log: appendEntries(emptyThreadLog(THREAD, first - 1), numbers.map(message)).log, state: null, progress: NO_PROGRESS, delivery: "following", error: null, loadingEarlier: false };
}

async function show(snapshot: LiveThreadSnapshot, highlightedEntry: number | null, addressKey: string): Promise<void> {
  await act(async () => {
    root.render(createElement(ThreadLiveContext.Provider, { value: client }, createElement(EntryLog, { threadId: THREAD, live: snapshot, highlightedEntry, addressKey, followEnd: false })));
    await Promise.resolve();
  });
  vi.advanceTimersToNextFrame();
}

const entryElement = (number: number) => host.querySelector(`[id="${entryAnchor(number)}"]`);

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.useFakeTimers();
  vi.stubGlobal("IntersectionObserver", class { observe() { /* the log's end is out of view */ } disconnect() { /* nothing to stop */ } });
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: false, media: query }));
  HTMLElement.prototype.scrollIntoView = () => undefined;
  host = document.createElement("div");
  field = document.createElement("textarea");
  document.body.append(host, field);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  host.remove();
  field.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("shows and marks the entry the Run was opened at, and leaves focus where the person is typing", async () => {
  field.focus();

  await show(live(1, 5), 3, "opened");

  expect(document.activeElement).toBe(field);
  expect(entryElement(3)?.hasAttribute("data-jumped")).toBe(true);
});

it("lands focus on the entry a followed link names, again when the same link is followed again", async () => {
  await show(live(1, 5), null, "opened");

  await show(live(1, 5), 3, "first click");
  expect(document.activeElement).toBe(entryElement(3));

  field.focus();
  await show(live(1, 5), 3, "same link again");
  expect(document.activeElement).toBe(entryElement(3));
});

it("lands on an entry before the log once the earlier entries are read in", async () => {
  await show(live(6, 9), null, "opened");
  await show(live(6, 9), 3, "link to an earlier entry");
  expect(entryElement(3)).toBeNull();

  await show(live(1, 9), 3, "link to an earlier entry");

  expect(document.activeElement).toBe(entryElement(3));
});
