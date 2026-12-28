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
import type { LiveThreadEntries } from "../live/liveThread";
import type { ThreadLiveClient } from "../live/threadLiveClient";
import { appendEntries, emptyThreadLog } from "../live/threadLog";
import { entryAnchor } from "./entryAnchors";
import EntryLog from "./EntryLog";
import { entry, message, THREAD } from "./logFixtures";
import type { LogFollowPlace } from "./logFollow";

vi.mock("./ThreadEntryView", () => ({
  default: ({ entry: shown }: { entry: { number: number } }) =>
    createElement("li", { id: entryAnchor(shown.number) }, `entry ${String(shown.number)}`),
}));

let host: HTMLDivElement;
let field: HTMLTextAreaElement;
let root: Root;
// The Run page's scroll pane around the log: 1,000 px of content in 400, at its end until a test moves it.
const pane = { top: 600, height: 1000 };
let scroll: ReturnType<typeof vi.fn<HTMLElement["scrollIntoView"]>>;
// The log has loaded, so its live socket is open; one state object, as the client keeps it between reads.
const OPEN: LiveConnectionState = { status: "open" };
const client = {
  loadEarlier: vi.fn(() => Promise.resolve()),
  connectionState: () => OPEN,
  thread: () => undefined,
  subscribe: () => () => undefined,
} as unknown as ThreadLiveClient;

function live(first: number, last: number, problemAt: number | null = null): LiveThreadEntries {
  const numbers = Array.from({ length: last - first + 1 }, (_, index) => first + index);
  const entries = numbers.map((number) => (number === problemAt ? problem(number) : message(number)));
  return {
    log: appendEntries(emptyThreadLog(THREAD, first - 1), entries).log,
    delivery: "following",
    error: null,
    loadingEarlier: false,
    earlierError: null,
  };
}

/** A step's recorded failure, as the runner writes it. */
function problem(number: number) {
  return entry(number, {
    kind: "problem",
    concerns: { candidate: null, step_key: "annotate", thread_id: THREAD },
    problem: {
      code: "fictional_failure",
      title: "Fictional failure",
      status: 500,
      detail: "The fictional step failed.",
      details: {},
    },
  });
}

/** The reader scrolls the pane up by `pixels`; with `reported`, the browser has told the page by a scroll event. */
async function readerMovesUp(pixels: number, reported: boolean): Promise<void> {
  pane.top -= pixels;
  if (reported)
    await act(async () => {
      host.dispatchEvent(new Event("scroll"));
      await Promise.resolve();
    });
}

const offers = (text: RegExp) => [...host.querySelectorAll("button")].filter((button) => text.test(button.textContent));

async function show(
  snapshot: LiveThreadEntries | undefined,
  highlightedEntry: number | null,
  addressKey: string,
  follow: LogFollowPlace = "held",
  sentEntry: number | null = null,
): Promise<void> {
  await act(async () => {
    root.render(
      createElement(
        ThreadLiveContext.Provider,
        { value: client },
        createElement(EntryLog, { threadId: THREAD, live: snapshot, highlightedEntry, addressKey, follow, sentEntry }),
      ),
    );
    await Promise.resolve();
  });
  vi.advanceTimersToNextFrame();
}

const entryElement = (number: number) => host.querySelector(`[id="${entryAnchor(number)}"]`);

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.useFakeTimers();
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: false, media: query }));
  scroll = vi.fn<HTMLElement["scrollIntoView"]>();
  HTMLElement.prototype.scrollIntoView = scroll;
  host = document.createElement("div");
  host.style.overflowY = "auto";
  Object.assign(pane, { top: 600, height: 1000 });
  Object.defineProperties(host, {
    scrollTop: {
      get: () => pane.top,
      set: (top: number) => {
        pane.top = top;
      },
    },
    scrollHeight: { get: () => pane.height },
    clientHeight: { get: () => 400 },
  });
  field = document.createElement("textarea");
  document.body.append(host, field);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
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

// Spec: Johannes 12 Nov 13:56-14:08, "same behaviour as t3 code!" (#204): a reader who moved up is never moved, also
// when output arrives before the browser reports the move; new output is offered once, and the offer resumes following.
it("keeps a reader who moved up where they are and offers one jump to the end that resumes following", async () => {
  await show(live(1, 5), null, "opened", "paneEnd");
  await readerMovesUp(60, false);
  scroll.mockClear();
  await show(live(1, 6), null, "opened", "paneEnd");
  await show(live(1, 7), null, "opened", "paneEnd");
  expect(scroll).not.toHaveBeenCalled();
  const jumps = offers(/New entries|Neue Einträge/);
  expect(jumps).toHaveLength(1);
  await act(async () => {
    jumps[0]?.click();
    await Promise.resolve();
  });
  const end = scroll.mock.contexts.at(-1);
  expect(end).toBeInstanceOf(HTMLElement);
  expect(offers(/New entries|Neue Einträge/)).toHaveLength(0);
  scroll.mockClear();
  await show(live(1, 8), null, "opened", "paneEnd");
  expect(scroll.mock.contexts).toEqual([end]);
});

it("follows again once the reader scrolls back to the end, and offers nothing for earlier entries", async () => {
  await show(live(6, 9), null, "opened", "paneEnd");
  await readerMovesUp(300, true);
  scroll.mockClear();
  await show(live(1, 9), null, "opened", "paneEnd");
  expect(scroll).not.toHaveBeenCalled();
  expect(offers(/New entries|Neue Einträge/)).toHaveLength(0);
  pane.top = 600;
  await act(async () => {
    host.dispatchEvent(new Event("scroll"));
    await Promise.resolve();
  });
  await show(live(1, 10), null, "opened", "paneEnd");
  expect(scroll).toHaveBeenCalledTimes(1);
  expect(offers(/New entries|Neue Einträge/)).toHaveLength(0);
});

// Spec: #209 item 4.2 where T3 Code has no answer: a following reader is shown a recorded problem; a reader
// elsewhere is not moved, and the offer names the problem and leads to it.
it("shows a following reader a recorded problem and offers it to a reader elsewhere", async () => {
  await show(live(1, 5), null, "opened", "paneEnd");
  scroll.mockClear();
  await show(live(1, 6, 6), null, "opened", "paneEnd");
  expect(scroll.mock.contexts).toEqual([entryElement(6)]);
  expect(scroll.mock.calls[0]?.[0]).toEqual({ block: "center" });

  await readerMovesUp(300, true);
  scroll.mockClear();
  await show(live(1, 7, 7), null, "opened", "paneEnd");
  expect(scroll).not.toHaveBeenCalled();
  const jumps = offers(/What went wrong|Was schiefging/);
  expect(jumps).toHaveLength(1);
  await act(async () => {
    jumps[0]?.click();
    await Promise.resolve();
  });
  expect(scroll.mock.contexts).toEqual([entryElement(7)]);
  expect(document.activeElement).toBe(entryElement(7));
});

it("keeps the address and a step holding the view ahead of automatic end following", async () => {
  await show(live(1, 5), null, "opened", "paneEnd");
  scroll.mockClear();
  await show(live(1, 6), 3, "entry link", "paneEnd");
  expect(scroll.mock.contexts).toEqual([entryElement(3)]);
  expect(document.activeElement).toBe(entryElement(3));
  scroll.mockClear();
  await show(live(1, 7), null, "step", "held");
  expect(scroll).not.toHaveBeenCalled();
});

// Spec: Bärbel's session, 26 Nov (IM-THREAD), WA-14 T9: a question sent from this page's message box shows, with its
// answer, also after the reader read elsewhere, while a step below waits, or after an address's jump landed (Sol r1
// P2-1); the newest entry then stays above the message box. A message from another tab moves no one (P2-2).
it("follows the end again when this page sends a message, keeping the newest entry above the message box", async () => {
  await show(live(1, 5), null, "opened", "held");
  await readerMovesUp(300, true);
  scroll.mockClear();
  await show(live(1, 6), null, "opened", "newestEntry", null);
  expect(scroll).not.toHaveBeenCalled();
  await show(live(1, 6), null, "opened", "newestEntry", 6);
  const end = scroll.mock.contexts.at(-1);
  expect(end).toBeInstanceOf(HTMLElement);
  expect((end as HTMLElement).className).toContain("--run-composer-height");
  expect(offers(/New entries|Neue Einträge/)).toHaveLength(0);
  scroll.mockClear();
  await show(live(1, 7), null, "opened", "newestEntry", 6);
  expect(scroll.mock.contexts).toEqual([end]);
  // follows a send past an address whose entry it has shown.
  await show(live(1, 5), null, "opened", "paneEnd");
  await show(live(1, 5), 3, "entry link", "paneEnd");
  expect(document.activeElement).toBe(entryElement(3));
  scroll.mockClear();
  await show(live(1, 6), 3, "entry link", "paneEnd");
  expect(scroll).not.toHaveBeenCalled();
  await show(live(1, 7), 3, "entry link", "paneEnd", 7);
  expect(scroll).toHaveBeenCalledTimes(1);
  expect(scroll.mock.contexts[0]).not.toBe(entryElement(3));
});

it("keeps a send made while the address's entry is still read in until the jump to it has landed", async () => {
  await show(live(6, 9), null, "opened", "paneEnd");
  await show(live(6, 10), 3, "entry link", "paneEnd", 10);
  scroll.mockClear();
  await show(live(1, 10), 3, "entry link", "paneEnd", 10);
  expect(document.activeElement).toBe(entryElement(3));
  // The jump up to the address's entry is a move up, as the browser reports it.
  await readerMovesUp(400, true);
  scroll.mockClear();
  await show(live(1, 11), 3, "entry link", "paneEnd", 10);
  expect(scroll).toHaveBeenCalledTimes(1);
  expect(scroll.mock.contexts[0]).not.toBe(entryElement(3));
});
