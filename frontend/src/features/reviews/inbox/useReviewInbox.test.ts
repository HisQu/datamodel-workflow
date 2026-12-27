// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Inbox } from "../../../api/content/reviewCollaborationApi";
import { inNewWindow } from "../../../projects/projectContextFixture";
import { notifyChangeSetsChanged } from "../../changeSets/changeSetEvents";
import { rereadReviewInbox, revalidateReviewInbox, useReviewInbox } from "./useReviewInbox";

/** The one reader of a project's review inbox, for the sidebar and the badge alike (TR-B3-04, F108). Fictional data only. */

const { getInbox } = vi.hoisted(() => ({ getInbox: vi.fn() }));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({ getInbox }));

const inboxWith = (waiting: number): Inbox => ({
  waitingForMe: [],
  sentBackToMe: [],
  myOpenProposals: [],
  knowledgeData: {
    waitingForMe: Array.from({ length: waiting }, (_, index) => ({
      source: `s${String(index)}`,
      iri: "i",
      document: "d",
      statements: 1,
      by: "u",
      recordedAt: "2026-10-29T01:00:00Z",
      newerPendingCount: 0,
      setAside: false,
      run: null,
    })),
    myProposals: [],
  },
  runsWaitingForYou: new Set(),
});

function Shows({ name }: { name: string }) {
  const state = useReviewInbox("project");
  return createElement(
    "span",
    { "data-name": name },
    state?.status === "loaded" ? String(state.value.knowledgeData.waitingForMe.length) : "-",
  );
}

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  getInbox.mockReset();
  getInbox.mockResolvedValue(inboxWith(0));
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

it("reads the inbox again when a change set changes, so a saved proposal shows in My open proposals (TR-B3-04)", async () => {
  await act(async () => {
    root.render(inNewWindow(createElement(Shows, { name: "sidebar" })));
    await Promise.resolve();
  });
  expect(getInbox).toHaveBeenCalledTimes(1);
  await act(async () => {
    notifyChangeSetsChanged();
    await Promise.resolve();
  });
  expect(getInbox).toHaveBeenCalledTimes(2);
});

it("reads once for every place that shows it, and a refresh reaches them all (F108, Sol r1 S3)", async () => {
  getInbox.mockResolvedValueOnce(inboxWith(0)).mockResolvedValueOnce(inboxWith(1));
  await act(async () => {
    root.render(
      inNewWindow([
        createElement(Shows, { key: "sidebar", name: "sidebar" }),
        createElement(Shows, { key: "badge", name: "badge" }),
      ]),
    );
    await Promise.resolve();
  });
  expect(getInbox).toHaveBeenCalledOnce();
  expect(host.textContent).toBe("00");
  await act(async () => {
    notifyChangeSetsChanged();
    await Promise.resolve();
  });
  expect(host.textContent).toBe("11");
});

it("reads once when a view asks again while the first read is on its way, and again once it is back (Sol r2b M2)", async () => {
  let answer: (inbox: Inbox) => void = () => undefined;
  getInbox.mockImplementationOnce(
    () =>
      new Promise<Inbox>((resolve) => {
        answer = resolve;
      }),
  );
  await act(async () => {
    root.render(inNewWindow(createElement(Shows, { name: "sidebar" })));
    await Promise.resolve();
  });
  revalidateReviewInbox("project");
  expect(getInbox).toHaveBeenCalledOnce();
  await act(async () => {
    answer(inboxWith(0));
    await Promise.resolve();
  });
  revalidateReviewInbox("project");
  expect(getInbox).toHaveBeenCalledTimes(2);
});

// Spec: WEB-1 review round 2, F4: Settle all announces one placement change per Run; the inbox, a full read on the
// server, is read again once for the whole burst, not once per Run.
it("reads the inbox once for a burst of placement changes", async () => {
  vi.useFakeTimers();
  try {
    await act(async () => {
      root.render(inNewWindow(createElement(Shows, { name: "badge" })));
      await Promise.resolve();
    });
    expect(getInbox).toHaveBeenCalledTimes(1);
    for (let change = 0; change < 7; change += 1) rereadReviewInbox("project");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1_000);
    });
    expect(getInbox).toHaveBeenCalledTimes(2);
  } finally {
    vi.useRealTimers();
  }
});
