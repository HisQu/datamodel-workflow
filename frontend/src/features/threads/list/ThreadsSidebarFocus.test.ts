// @vitest-environment happy-dom
import { act, createElement, useLayoutEffect, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { listThreads } from "../../../api/threads/threadsApi";
import { UiErrorException } from "../../../errors/uiError";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { notifyThreadListChanged } from "../data/threadListEvents";
import type { ProjectThreadList } from "./projectThreads";
import ThreadsSidebar from "./ThreadsSidebar";

vi.mock("react-i18next", async (original) => ({
  ...(await original<object>()),
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/threads/threadsApi", async (original) => ({
  ...(await original<object>()),
  listThreads: vi.fn(),
}));
// The socket is down, so the list is read over HTTP, until a test says what its feed answers.
const feed = vi.hoisted((): { list: ProjectThreadList | undefined } => ({ list: undefined }));
vi.mock("../live/threadLiveContext", async (original) => ({
  ...(await original<object>()),
  useLiveProject: () => feed.list,
}));
vi.mock("../../../projects/projectContext", async (original) => ({
  ...(await original<object>()),
  useProjects: () => ({ selectedProjectId: "project" }),
}));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ members: [], currentUserId: "ada", nameOf: (id: string) => id }),
}));
vi.mock("../data/useThreadPlacements", () => ({
  useThreadPlacements: () => ({ byThread: new Map(), now: 0, error: null, place: vi.fn(), drop: vi.fn() }),
}));
vi.mock("../../reviews", async (original) => ({
  ...(await original<object>()),
  revalidateReviewInbox: vi.fn(),
  useReviewInbox: () => undefined,
}));
vi.mock("../hosting/HostOfferInbox", () => ({ default: () => null }));
vi.mock("./NewThreadButton", () => ({ default: () => null }));
vi.mock("../../profile", async (original) => ({
  ...(await original<object>()),
  useUserPreferences: () => ({ preferences: { runsOrder: "started", settleWaiting: "end" } }),
}));

const RUN = {
  threadId: "run-1",
  projectId: "project",
  title: "Fictional charter",
  host: "ada",
  state: "saved",
  canSettle: true,
  canSnooze: true,
  lastEntryNumber: 1,
  lastEntryAt: "2026-11-05T12:00:00Z",
  createdAt: "2026-11-05T12:00:00Z",
  projection: { revision: 1, through_entry: 1, display_status: "done", waited_on_status: "done" },
} as ThreadSummary;

let host: HTMLDivElement;
let root: Root;
const settled = (then: () => void) =>
  act(async () => {
    then();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
/** What the first drawing after each `show` said, before any effect. */
let drawn: string[] = [];
function Drawn({ children }: { children: ReactNode }) {
  useLayoutEffect(() => {
    drawn.push(host.textContent);
  });
  return children;
}
const show = () =>
  settled(() => {
    const sidebar = createElement(MemoryRouter, null, createElement(ThreadsSidebar, { toDecide: null }));
    root.render(createElement(Drawn, null, withWorkspace(sidebar)));
  });
const title = () => document.querySelector<HTMLInputElement>("form input");

/** The Runs list, read once, with a Run's new title typed into its open dialog; every later reading fails. */
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  feed.list = undefined;
  drawn = [];
  vi.mocked(listThreads)
    .mockReset()
    .mockResolvedValueOnce([RUN])
    .mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  host = document.body.appendChild(document.createElement("div"));
  root = createRoot(host);
  await show();
  await settled(() => host.querySelector<HTMLElement>('[aria-label="threads.rename.title"]')?.click());
  const field = title();
  if (field === null) throw new Error("no rename dialog");
  await settled(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "Fictional deed");
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
});

// Spec: lost unsaved work is a defect. Coming back to the window reads the list again, asked for by nobody: when that
// fails, the dialog open in a row stays, with the title typed in it.
it("keeps a Run's typed title when the reading on coming back to the window fails", async () => {
  await settled(() => window.dispatchEvent(new Event("focus")));
  expect(listThreads).toHaveBeenCalledTimes(2);
  expect(title()?.value).toBe("Fictional deed");
});

// A change to the list may be the person's own, such as a Run they started: the old list would hide it.
it("shows that the list couldn't be read after a change to it", async () => {
  await settled(notifyThreadListChanged);
  expect(listThreads).toHaveBeenCalledTimes(2);
  expect(host.textContent).toContain("errors.retry");
});

// What the person may no longer see never stays: back online, the server refuses the project over the live feed, and
// the list kept until then goes at once: it isn't drawn again, nor by the answer to an earlier reading, while the next
// one is still out.
it("takes the kept Runs away as soon as the live feed says the project is refused", async () => {
  await settled(() => window.dispatchEvent(new Event("focus")));
  let answerEarlier: (runs: readonly ThreadSummary[]) => void = () => undefined;
  vi.mocked(listThreads)
    .mockReturnValueOnce(new Promise((resolve) => (answerEarlier = resolve)))
    .mockReturnValue(new Promise(() => undefined));
  await settled(() => window.dispatchEvent(new Event("focus")));
  expect(host.textContent).toContain(RUN.title);

  feed.list = { projectId: "project", threads: null, delivery: "refused", placementsChanged: 0 };
  await show();
  expect(drawn.at(-1)).not.toContain(RUN.title);
  await settled(() => {
    answerEarlier([RUN]);
  });
  expect(host.textContent).not.toContain(RUN.title);
  expect(title()).toBeNull();
});

it("keeps the Runs and an open dialog when the live feed fails for another reason", async () => {
  await settled(() => window.dispatchEvent(new Event("focus")));
  feed.list = { projectId: "project", threads: null, delivery: "failed", placementsChanged: 0 };
  await show();
  expect(title()?.value).toBe("Fictional deed");
});
