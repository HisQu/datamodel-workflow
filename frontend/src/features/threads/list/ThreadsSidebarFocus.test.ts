// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { listThreads } from "../../../api/threads/threadsApi";
import { parseProblemDetails } from "../../../api/http/problemDetails";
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
const show = () =>
  settled(() => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(ThreadsSidebar, { toDecide: null }))));
  });
const title = () => document.querySelector<HTMLInputElement>("form input");

/** The Runs list, read once, with a Run's new title typed into its open dialog; every later reading fails. */
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  feed.list = undefined;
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

// What the person may no longer see never stays: back online, the live feed fails, and the list kept until then is read
// again. A refused project takes it away; a fault that passes does not.
it.each([
  { status: 404, code: "resource_not_found", shown: false },
  { status: 503, code: "service_unavailable", shown: true },
])("asks for the kept list again when the live feed fails ($status)", async ({ status, code, shown }) => {
  await settled(() => window.dispatchEvent(new Event("focus")));
  const problem = parseProblemDetails({ status, code });
  if (problem === null) throw new Error("no problem details");
  vi.mocked(listThreads).mockRejectedValue(new UiErrorException({ kind: "problem", problem }));
  feed.list = { projectId: "project", threads: null, delivery: "failed", placementsChanged: 0 };
  await show();
  expect(listThreads).toHaveBeenCalledTimes(3);
  expect(host.textContent.includes(RUN.title)).toBe(shown);
  expect(title()?.value).toBe(shown ? "Fictional deed" : undefined);
});
