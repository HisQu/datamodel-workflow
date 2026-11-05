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
let observeEnd: (visible: boolean) => void;
let observedEnds: Element[];
let scroll: ReturnType<typeof vi.fn<HTMLElement["scrollIntoView"]>>;
// The log has loaded, so its live socket is open; one state object, as the client keeps it between reads.
const OPEN: LiveConnectionState = { status: "open" };
const client = { loadEarlier: vi.fn(() => Promise.resolve()), connectionState: () => OPEN, subscribe: () => () => undefined } as unknown as ThreadLiveClient;

function live(first: number, last: number): LiveThreadSnapshot {
  const numbers = Array.from({ length: last - first + 1 }, (_, index) => first + index);
  return { log: appendEntries(emptyThreadLog(THREAD, first - 1), numbers.map(message)).log, state: null, progress: NO_PROGRESS, delivery: "following", error: null, loadingEarlier: false };
}

async function show(snapshot: LiveThreadSnapshot | undefined, highlightedEntry: number | null, addressKey: string, followEnd = false): Promise<void> {
  await act(async () => {
    root.render(createElement(ThreadLiveContext.Provider, { value: client }, createElement(EntryLog, { threadId: THREAD, live: snapshot, highlightedEntry, addressKey, followEnd })));
    await Promise.resolve();
  });
  vi.advanceTimersToNextFrame();
}

const entryElement = (number: number) => host.querySelector(`[id="${entryAnchor(number)}"]`);

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.useFakeTimers();
  observedEnds = [];
  vi.stubGlobal("IntersectionObserver", class {
    constructor(callback: IntersectionObserverCallback) {
      observeEnd = (isIntersecting) => { callback([{ isIntersecting } as IntersectionObserverEntry], this as unknown as IntersectionObserver); };
    }
    observe(element: Element) { observedEnds.push(element); }
    disconnect() { /* nothing to stop */ }
  });
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: false, media: query }));
  scroll = vi.fn<HTMLElement["scrollIntoView"]>();
  HTMLElement.prototype.scrollIntoView = scroll;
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

// Spec: P1 and Johannes 5 Nov 14:47: a loaded Run follows only an already-following reader;
// two new tails while away offer one jump. A prepend, progress or layout change is not a new tail.
it("binds after loading, keeps an away reader still, and offers one jump that resumes following", async () => {
  await show(undefined, null, "opened", true);
  await show(live(1, 5), null, "opened", true);
  expect(observedEnds).toHaveLength(1);
  const end = observedEnds[0];
  await act(async () => { observeEnd(false); await Promise.resolve(); });
  scroll.mockClear();
  await show(live(1, 6), null, "opened", true);
  await show(live(1, 7), null, "opened", true);
  expect(scroll).not.toHaveBeenCalled();
  const buttons = [...host.querySelectorAll("button")].filter((button) => /New entries|Neue Einträge/.test(button.textContent));
  expect(buttons).toHaveLength(1);
  await act(async () => { buttons[0]?.click(); await Promise.resolve(); });
  expect(scroll.mock.contexts.at(-1)).toBe(end);
  expect(host.textContent).not.toMatch(/New entries|Neue Einträge/);
  scroll.mockClear();
  await show(live(1, 8), null, "opened", true);
  expect(scroll.mock.contexts.at(-1)).toBe(end);
});

it("follows at the end, clears the offer on reaching it, and never offers for a prepend", async () => {
  await show(live(6, 9), null, "opened", true);
  await act(async () => { observeEnd(true); await Promise.resolve(); });
  scroll.mockClear();
  await show(live(6, 10), null, "opened", true);
  expect(scroll.mock.contexts.at(-1)).toBe(observedEnds[0]);
  expect(host.textContent).not.toMatch(/New entries|Neue Einträge/);
  await act(async () => { observeEnd(false); await Promise.resolve(); });
  scroll.mockClear();
  await show(live(1, 10), null, "opened", true);
  expect(scroll).not.toHaveBeenCalled();
  expect(host.textContent).not.toMatch(/New entries|Neue Einträge/);
  await show(live(1, 11), null, "opened", true);
  expect(host.textContent).toMatch(/New entries|Neue Einträge/);
  await act(async () => { observeEnd(true); await Promise.resolve(); });
  expect(host.textContent).not.toMatch(/New entries|Neue Einträge/);
});

it("keeps the address and followEnd=false ahead of automatic end following", async () => {
  await show(live(1, 5), null, "opened", true);
  scroll.mockClear();
  await show(live(1, 6), 3, "entry link", true);
  expect(scroll.mock.contexts).toEqual([entryElement(3)]);
  expect(document.activeElement).toBe(entryElement(3));
  scroll.mockClear();
  await show(live(1, 7), null, "step", false);
  expect(scroll).not.toHaveBeenCalled();
});
