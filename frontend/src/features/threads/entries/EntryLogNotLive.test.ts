// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { fakeSockets, type FakeSocket } from "../live/liveSocketDouble";
import ThreadLiveProvider from "../live/ThreadLiveProvider";
import { useLiveEntries, useWatchThread } from "../live/threadLiveContext";
import { entryAnchor } from "./entryAnchors";
import EntryLog from "./EntryLog";
import { message, THREAD } from "./logFixtures";

/**
 * Spec: threads.md T-15 (PRV-195): a page that holds a Run's entries and has had no open live connection for 10 s says
 * that it is not live, with a way to try again, until the connection opens. A shorter drop says nothing, and a
 * connection that never opened keeps its own text. A link's entry lands below the notice, which stays in view.
 * The real provider and log over a socket double. Fictional data.
 */

vi.mock("../../../serverStatus/appBuild", async (original) => ({
  ...(await original<object>()),
  servedBuildIsNewer: () => Promise.resolve(false),
}));
vi.mock("./ThreadEntryView", () => ({
  default: ({ entry }: { entry: { number: number } }) =>
    createElement("li", { id: entryAnchor(entry.number) }, `entry ${String(entry.number)}`),
}));
// It asks the server which outputs are recorded, which is not this test's.
vi.mock("./UnrecordedOutputsProvider", () => ({ default: ({ children }: { children: ReactNode }) => children }));

const NOT_LIVE = "This page is not live: its entries may be out of date.";
const NEVER_LOADED = "Entries can't load: no live connection to the server.";
let sockets: FakeSocket[];
let host: HTMLDivElement;
let root: Root;
let scroll: ReturnType<typeof vi.fn<HTMLElement["scrollIntoView"]>>;

function OpenRun({ linkedEntry }: { linkedEntry: number | null }) {
  useWatchThread(THREAD, 0);
  const live = useLiveEntries(THREAD);
  return createElement(EntryLog, {
    threadId: THREAD,
    live,
    highlightedEntry: linkedEntry,
    addressKey: linkedEntry === null ? "opened" : "link followed",
    follow: "paneEnd",
    sentEntry: null,
  });
}

function show(linkedEntry: number | null) {
  act(() => {
    root.render(createElement(ThreadLiveProvider, null, createElement(OpenRun, { linkedEntry })));
  });
}

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  scroll = vi.fn<HTMLElement["scrollIntoView"]>();
  HTMLElement.prototype.scrollIntoView = scroll;
  await i18n.changeLanguage("en");
  const { made, createSocket } = fakeSockets();
  sockets = made;
  // The browser's constructor, whose constants the client reads.
  const Socket = vi.fn(function () {
    return createSocket();
  });
  vi.stubGlobal("WebSocket", Object.assign(Socket, { OPEN: 1, CLOSED: 3 }));
  host = document.createElement("div");
  host.style.overflowY = "auto";
  document.body.append(host);
  root = createRoot(host);
  show(null);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function happens(event: "open" | "close") {
  act(() => {
    sockets.at(-1)?.fire(event);
  });
}
async function opensWithEntries() {
  happens("open");
  await act(async () => {
    const data = JSON.stringify({ type: "entries", thread_id: THREAD, entries: [message(1), message(2)] });
    sockets.at(-1)?.fire("message", { data });
    await Promise.resolve();
  });
  expect(host.textContent).toContain("entry 2");
}
/** Time passes in which every new try fails. */
function fails(milliseconds: number) {
  for (let passed = 0; passed < milliseconds; passed += 100) {
    act(() => {
      vi.advanceTimersByTime(100);
    });
    if (sockets.at(-1)?.readyState === 0) happens("close");
  }
}
const tryAgain = () => [...host.querySelectorAll("button")].find((button) => button.textContent === "Try again");

it("says that entries held may be out of date once no connection was open for 10 s, until one opens", async () => {
  // A connection that never opened holds no entries, and says so in its own words.
  fails(30_000);
  expect(host.textContent).toContain(NEVER_LOADED);
  expect(host.textContent).not.toContain(NOT_LIVE);
  act(() => {
    tryAgain()?.click();
  });
  await opensWithEntries();
  happens("close");
  fails(9900);
  expect(host.textContent).not.toContain(NOT_LIVE);
  fails(200);
  expect(host.textContent).toContain(NOT_LIVE);
  expect(host.textContent).toContain("entry 2");

  // The tries that go on by themselves don't take it away; one the person asks for starts at once.
  fails(60_000);
  expect(host.textContent).toContain(NOT_LIVE);
  const tries = sockets.length;
  act(() => {
    tryAgain()?.click();
  });
  expect(sockets).toHaveLength(tries + 1);
  happens("open");
  expect(host.textContent).not.toContain(NOT_LIVE);
});

it("says nothing of drops shorter than 10 s, however many follow each other", async () => {
  await opensWithEntries();
  for (let drop = 0; drop < 3; drop += 1) {
    happens("close");
    fails(6000);
    // The next try, 7.5 s after the drop, opens.
    act(() => {
      vi.advanceTimersByTime(1500);
    });
    expect(host.textContent).not.toContain(NOT_LIVE);
    happens("open");
    act(() => {
      vi.advanceTimersByTime(8000);
    });
  }
  // The next one lasts: its 10 s are its own.
  happens("close");
  fails(9900);
  expect(host.textContent).not.toContain(NOT_LIVE);
  fails(200);
  expect(host.textContent).toContain(NOT_LIVE);
});

it("lands a link to an entry taller than the pane below the notice, not under it", async () => {
  await opensWithEntries();
  happens("close");
  fails(10_100);
  vi.spyOn(host, "clientHeight", "get").mockReturnValue(400);
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockImplementation(function (this: HTMLElement) {
    return this.getAttribute("role") === "status" ? 60 : 900;
  });
  show(1);
  const entry = host.querySelector<HTMLElement>(`[id="${entryAnchor(1)}"]`);
  expect(scroll.mock.contexts.at(-1)).toBe(entry);
  expect(scroll.mock.calls.at(-1)?.[0]).toMatchObject({ block: "start" });
  expect(entry?.style.scrollMarginTop).toBe("60px");
});
