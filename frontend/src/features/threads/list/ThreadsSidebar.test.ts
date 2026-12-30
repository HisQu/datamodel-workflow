// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { Inbox, InboxEntry } from "../../../api/content/reviewCollaborationApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ThreadsSidebar from "./ThreadsSidebar";

/** New Thread is never hidden without saying why (F107, P-B). Fictional data only. */

const { chosen, prepare, retry, place } = vi.hoisted(() => {
  const chosen: {
    order: "started" | "last_activity";
    settleWaiting: "end" | "keep_waiting";
    core: boolean;
    mayPropose: boolean;
    failed: boolean;
    inboxFailed: boolean;
    threads: ThreadSummary[];
    placements: Map<string, ThreadPlacement>;
    waiting: InboxEntry[];
    runsWaiting: Set<string>;
    names: Record<string, string>;
  } = {
    order: "started",
    settleWaiting: "end",
    core: false,
    mayPropose: true,
    failed: false,
    inboxFailed: false,
    threads: [],
    placements: new Map(),
    waiting: [],
    runsWaiting: new Set(),
    names: {},
  };
  return { chosen, prepare: vi.fn(), retry: vi.fn(), place: vi.fn() };
});

vi.mock("react-i18next", async () => {
  const { createElement: element } = await import("react");
  return {
    useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
    Trans: ({ i18nKey, components }: { i18nKey: string; components?: Record<string, ReactNode> }) =>
      element("span", null, i18nKey, ...Object.values(components ?? {})),
  };
});
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({
    selectedProjectId: "project",
    selectedProject: chosen.failed
      ? { status: "failed", error: { kind: "serverUnreachable" } }
      : {
          status: "loaded",
          value: {
            project: { projectId: "project", name: "Fictional", installationOwned: chosen.core, basis: null },
            decisions: new Map(),
          },
        },
    refreshSelectedProject: retry,
  }),
  chosenProjectDecision: (_projects: unknown, action: string) =>
    action === "propose_change" && chosen.mayPropose
      ? { refusal: null, concern: null, remedy: null, projectId: "project" }
      : { refusal: "missing_permission", concern: "viewer", remedy: null, projectId: "project" },
}));
vi.mock("../prepare/useThreadPreparation", () => ({ useThreadPreparation: () => ({ prepare }) }));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ members: [], currentUserId: "ada", nameOf: (id: string) => chosen.names[id] ?? id }),
}));
// The reader filters by Workflow (#192); this one as module C does, by what each Run follows now.
vi.mock("../data/useProjectThreads", async () => {
  const { runsOfWorkflow } = await import("./workflowRuns");
  return {
    useProjectThreads: (_project: string, workflow: string | null = null) => ({
      state: { status: "loaded", value: workflow === null ? chosen.threads : runsOfWorkflow(chosen.threads, workflow) },
      reload: vi.fn(),
    }),
  };
});
vi.mock("../data/useThreadPlacements", () => ({
  useThreadPlacements: () => ({ byThread: chosen.placements, now: 0, error: null, place, drop: vi.fn() }),
}));
vi.mock("../../reviews", async (importOriginal) => ({
  ...(await importOriginal<Record<string, unknown>>()),
  revalidateReviewInbox: vi.fn(),
  useReviewInbox: () =>
    chosen.inboxFailed
      ? { status: "failed", error: { kind: "serverUnreachable" } }
      : {
          status: "loaded",
          value: {
            waitingForMe: chosen.waiting,
            sentBackToMe: [],
            myOpenProposals: [],
            knowledgeData: { waitingForMe: [], myProposals: [] },
            runsWaitingForYou: chosen.runsWaiting,
          } satisfies Inbox,
        },
}));
vi.mock("../hosting/HostOfferInbox", () => ({ default: () => null }));
vi.mock("../../profile", async (original) => ({
  ...(await original<object>()),
  useUserPreferences: () => ({ preferences: { runsOrder: chosen.order, settleWaiting: chosen.settleWaiting } }),
}));
vi.mock("../../items", async (original) => ({
  ...(await original<object>()),
  ItemReferenceName: () => "Fictional Workflow",
}));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  chosen.order = "started";
  chosen.settleWaiting = "end";
  place.mockClear();
  chosen.core = false;
  chosen.mayPropose = true;
  chosen.failed = false;
  chosen.inboxFailed = false;
  chosen.threads = [];
  chosen.placements.clear();
  chosen.waiting = [];
  chosen.runsWaiting = new Set();
  chosen.names = { ada: "Ada", bo: "Bo", cy: "Cy" };
  localStorage.clear();
  prepare.mockClear();
  retry.mockClear();
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

function show(path = "/") {
  act(() => {
    root.render(
      withWorkspace(
        createElement(MemoryRouter, { initialEntries: [path] }, createElement(ThreadsSidebar, { toDecide: null })),
      ),
    );
  });
}

function newThreadButton(): HTMLButtonElement | undefined {
  return [...host.querySelectorAll("button")].find((element) =>
    element.textContent.includes("threads.prepare.run.newThread"),
  );
}

it("keeps New Thread in the read-only DMW core, unavailable, with the core's reason for screen readers and on focus (F107)", () => {
  chosen.core = true;
  chosen.mayPropose = false;
  show();
  const button = newThreadButton();
  expect(button?.getAttribute("aria-disabled")).toBe("true");
  const reason = host.querySelector(`[id="${button?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toContain("threads.start.coreReadOnly");
  act(() => {
    button?.click();
  });
  expect(prepare).not.toHaveBeenCalled();
});

// Spec: GS-8: where a permission is missing, the served decision says why, not a role.
it("says why from the served decision when the person may not start Threads", () => {
  chosen.mayPropose = false;
  show();
  const reason = host.querySelector(`[id="${newThreadButton()?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toContain("refusals.missing_permission");
  act(() => {
    newThreadButton()?.click();
  });
  expect(prepare).not.toHaveBeenCalled();
});

// Spec: P-B and the 3 Dec session (W2's walk): what waits for the person is read apart from the Runs, so when that read
// fails the sidebar says so, with its cause and a retry, and never "No Runs yet" over what it could not read.
it("shows a failed read of what waits for you with a retry, not the empty list", () => {
  chosen.inboxFailed = true;
  show();
  expect(host.textContent).not.toContain("threads.list.empty");
  expect([...host.querySelectorAll("button")].some((button) => button.textContent.includes("errors.retry"))).toBe(true);
});

// Spec: #237 (Patrick): New Run keeps the page it starts from; it is the preparation's context, so it opens beside it.
it("starts a new Thread in the Thread view's preparation, as the one entry (F110), with the page it starts from as its context", () => {
  show();
  const button = newThreadButton();
  expect(button?.hasAttribute("aria-disabled")).toBe(false);
  act(() => {
    button?.click();
  });
  expect(prepare).toHaveBeenCalledWith(
    expect.objectContaining({
      kind: "run",
      projectId: "project",
      returnTo: expect.stringMatching(/^\//) as unknown,
      workflow: null,
    }),
    { placement: "newTab" },
  );
});

it("says when the project couldn't be read, with a retry, instead of hiding New Thread (Sol r1 S1)", () => {
  chosen.failed = true;
  show();
  const retryButton = [...host.querySelectorAll("button")].find(
    (element) => element !== host.querySelector("button[aria-expanded]"),
  );
  expect(retryButton).toBeDefined();
  act(() => {
    retryButton?.click();
  });
  expect(retry).toHaveBeenCalled();
});

// Spec: P4; Johannes, 5 Nov 15:35: Shared groups by person, including their waiting Runs;
// one row per Run (IM-THREADS), selected rows accessible while collapsed, explicit pins retained.
it.each([false, true])("groups shared waiting Runs by host ID, even with equal names (%s)", (sameName) => {
  if (sameName) chosen.names["cy"] = "Bo";
  chosen.threads = ["mine", "bo-review", "bo-other", "cy-run", "cy-pin"].map((threadId, index) => ({
    threadId,
    projectId: "project",
    title: threadId,
    host: index === 0 ? "ada" : index < 3 ? "bo" : "cy",
    state: "saved",
    attachedConnector: null,
    parent: null,
    canSettle: true,
    canSnooze: true,
    lastEntryNumber: 1,
    lastEntryAt: "2026-11-05T12:00:00Z",
    createdAt: `2026-11-05T12:00:0${index}Z`,
    latestTurnRequestedAt: null,
    latestTurnFinishedAt: null,
    latestPersonWrittenAt: null,
    subject: null,
    projection: {
      revision: 1,
      through_entry: 1,
      display_status: threadId === "bo-review" ? "ready" : "done",
      waited_on_status: threadId === "bo-review" ? "input" : "done",
    },
  }));
  chosen.placements.set("cy-pin", { pinnedAt: "2026-11-05T12:00:00Z" } as ThreadPlacement);
  chosen.waiting = [
    {
      review: {
        changeSet: {
          changeSetId: "shared-proposal",
          projectId: "project",
          title: "Review proposal",
          description: "",
          state: "open",
          openedBy: "bo",
          openedAt: "2026-11-05T12:00:00Z",
          history: [],
          originThreadEntries: ["bo-review#7"],
          merge: null,
        },
        head: "head",
        touchedCount: 1,
        uncoveredCount: 1,
        checkStatus: null,
        conflictCounts: null,
        callerApprovedHead: false,
        lastDecisionAt: null,
        reviewSubject: null,
      },
      toApprove: true,
      requests: [],
      openCandidateCount: 0,
      sentBack: null,
      setAside: false,
      run: "bo-review",
    },
  ];
  // Module C says the Run the proposal was made in waits for Ada.
  chosen.runsWaiting = new Set(["bo-review"]);
  show(appPaths.thread("bo-review"));
  const shared = [...host.querySelectorAll("button")].find((button) =>
    button.textContent.includes("threads.list.placement.shared"),
  );
  expect(shared?.getAttribute("aria-expanded")).toBe("false");
  expect(
    shared?.parentElement?.querySelector(`a[href="${appPaths.thread("bo-review")}"]`)?.getAttribute("aria-current"),
  ).toBe("page");
  expect(host.querySelectorAll(`a[href="${appPaths.thread("bo-review")}"]`)).toHaveLength(1);
  expect(host.textContent).not.toContain("Review proposal");
  expect(host.querySelectorAll(`a[href="${appPaths.thread("cy-pin")}"]`)).toHaveLength(1);
  act(() => {
    shared?.click();
  });
  const groups = [
    ...(shared?.parentElement?.querySelectorAll<HTMLButtonElement>("button[aria-expanded]") ?? []),
  ].filter((button) => button !== shared);
  expect(groups.map((button) => button.textContent)).toEqual(sameName ? ["Bo", "Bo"] : ["Cy", "Bo"]);
  const bo = groups[1];
  expect(bo?.getAttribute("aria-expanded")).toBe("false");
  expect(bo?.parentElement?.textContent).toContain("threads.status.input.label");
  for (const group of groups)
    act(() => {
      group.click();
    });
  expect([...(bo?.parentElement?.querySelectorAll("a") ?? [])].map((row) => row.textContent)).toEqual([
    expect.stringContaining("bo-other"),
    expect.stringContaining("bo-review"),
  ]);
  expect(host.querySelectorAll("a")).toHaveLength(5);
  // Collapse only Cy: the same display name must not merge host groups or their stored state.
  act(() => {
    groups[0]?.click();
  });
  expect(host.querySelector(`a[href="${appPaths.thread("cy-run")}"]`)).toBeNull();
  expect(host.querySelector(`a[href="${appPaths.thread("bo-other")}"]`)).not.toBeNull();
});

// Spec: #192 ("alle Threads die zu diesem Workflow gehören") and IM-THREADS (filtering lives in the sidebar): an address
// naming a Workflow lists only the Runs that follow it, at any version, until the person asks for all Runs again.
it("lists only a Workflow's Runs for an address that names it, until all Runs are asked for", () => {
  const item = "01a15806-0000-7000-8000-000000000001";
  const run = (threadId: string, workflow: string | null) => ({
    threadId,
    projectId: "project",
    title: threadId,
    host: "ada",
    state: "saved" as const,
    attachedConnector: null,
    parent: null,
    canSettle: true,
    canSnooze: true,
    lastEntryNumber: 1,
    lastEntryAt: "2026-11-05T12:00:00Z",
    createdAt: "2026-11-05T12:00:00Z",
    latestTurnRequestedAt: null,
    latestTurnFinishedAt: null,
    latestPersonWrittenAt: null,
    subject: null,
    projection: {
      revision: 1,
      through_entry: 1,
      display_status: "done" as const,
      waited_on_status: "done" as const,
      ...(workflow === null ? {} : { workflow: { reference: workflow, active: true, completed: false } }),
    },
  });
  chosen.threads = [
    run("first", `${item}@${"a".repeat(40)}`),
    run("free", null),
    run("second", `${item}@${"b".repeat(40)}`),
  ];
  show(appPaths.runOfWorkflow("first", `${item}@${"a".repeat(40)}`));
  const listed = () =>
    [...host.querySelectorAll("nav a")]
      .map((link) => link.textContent)
      .filter((text) => ["first", "free", "second"].some((title) => text.includes(title)));
  expect(host.textContent).toContain("threads.list.ofWorkflow");
  expect(listed()).toHaveLength(2);
  // A Run opened from the filtered list keeps the filter in its address, so a reload shows the same list (#192).
  expect(
    host.querySelector(`a[href="${appPaths.runOfWorkflow("second", `${item}@${"a".repeat(40)}`)}"]`),
  ).not.toBeNull();
  const all = [...host.querySelectorAll("button")].find(
    (button) => button.getAttribute("aria-label") === "threads.list.allRuns",
  );
  act(() => {
    all?.click();
  });
  expect(listed()).toHaveLength(3);
  expect(host.textContent).not.toContain("threads.list.ofWorkflow");
  expect(host.querySelector(`a[href="${appPaths.thread("second")}"]`)).not.toBeNull();
});

// Spec: Johannes, 30 Nov 13:33 ("by default sorted by when a Run's first message was sent ... last activity is a
// sorting option and a personal preference") and 15 Dec ("just like in t3 code"; "its a setting under personal
// preferences"): the list orders by the person's remembered choice, and each row's time is the one it is ordered by
// and says so on hover.
it("orders the Runs by the person's remembered choice and says which time each row shows", () => {
  const run = (threadId: string, createdAt: string, latestTurnFinishedAt: string | null) => ({
    threadId,
    projectId: "project",
    title: threadId,
    host: "ada",
    state: "saved" as const,
    attachedConnector: null,
    parent: null,
    canSettle: true,
    canSnooze: true,
    lastEntryNumber: 1,
    lastEntryAt: "2026-11-30T12:00:00Z",
    createdAt,
    latestTurnRequestedAt: null,
    latestTurnFinishedAt,
    latestPersonWrittenAt: null,
    subject: null,
    projection: { revision: 1, through_entry: 1, display_status: "done" as const, waited_on_status: "done" as const },
  });
  chosen.threads = [
    run("older-but-busy", "2026-11-01T09:00:00Z", "2026-11-20T09:00:00Z"),
    run("newer-and-quiet", "2026-11-10T09:00:00Z", null),
  ];
  const listed = () =>
    [...host.querySelectorAll("nav a")].map((link) => link.textContent).filter((text) => text.includes("-"));
  const times = () =>
    [...host.querySelectorAll("nav time")].map((time) => [
      time.getAttribute("dateTime"),
      time.getAttribute("title")?.split(" ")[0],
    ]);
  show();
  expect(listed()[0]).toContain("newer-and-quiet");
  expect(times()).toEqual([
    ["2026-11-10T09:00:00Z", "threads.list.time.started"],
    ["2026-11-01T09:00:00Z", "threads.list.time.started"],
  ]);

  chosen.order = "last_activity";
  show();
  expect(listed()[0]).toContain("older-but-busy");
  expect(times()[0]).toEqual(["2026-11-20T09:00:00Z", "threads.list.time.last_activity"]);
});

// Spec: Johannes, 1 Dec 13:07 ("settle input threads and autoamtically have it just settled by rejecting without giving
// areason") and 15 Dec ("can't i have some setting to autodecline them?"); the orchestrator, 15 Dec: by default Settle
// ends a Run the person hosts that waits for their input, and says so; "keep it waiting" keeps today's Settle. Whether
// it ends is module C's Settle's to decide (WEB-1, 20 Dec): the row words it, and its Settle may end the Run only where
// the row said so (review round 2, F2: never end a Run the person wasn't told would end).
it.each(["end", "keep_waiting"] as const)(
  "settles a waiting Run as the person's preference says (%s)",
  (settleWaiting) => {
    chosen.settleWaiting = settleWaiting;
    chosen.threads = ["asks", "asks-too", "quiet"].map((threadId, index) => ({
      threadId,
      projectId: "project",
      title: threadId,
      host: "ada",
      state: "saved",
      attachedConnector: null,
      parent: null,
      canSettle: true,
      canSnooze: true,
      lastEntryNumber: 1,
      lastEntryAt: "2026-11-05T12:00:00Z",
      createdAt: `2026-11-05T12:00:0${index}Z`,
      latestTurnRequestedAt: null,
      latestTurnFinishedAt: null,
      latestPersonWrittenAt: null,
      subject: null,
      projection: {
        revision: 1,
        through_entry: 1,
        display_status: threadId !== "quiet" ? "input" : "done",
        waited_on_status: threadId !== "quiet" ? "input" : "done",
      },
    }));
    show();
    const settle = (threadId: string) =>
      host
        .querySelector(`a[href="${appPaths.thread(threadId)}"]`)
        ?.closest("li")
        ?.querySelector<HTMLButtonElement>('button[aria-label="threads.list.placement.settle"]');
    const ends = settleWaiting === "end";
    expect(settle("asks")?.title).toBe(
      ends ? "threads.list.placement.settleEndsTitle" : "threads.list.placement.settleWaitingTitle",
    );
    act(() => {
      settle("asks")?.click();
      settle("quiet")?.click();
    });
    expect(place.mock.calls).toEqual([
      ["asks", "settle", undefined, ends],
      ["quiet", "settle", undefined, false],
    ]);

    // Settle all, open for Runs the list no longer holds, goes with them.
    const settlingAll = () => document.body.textContent.includes("settleAllWaitingTitle");
    act(() => {
      [...host.querySelectorAll("button")].find(({ textContent }) => textContent.endsWith("settleAllWaiting"))?.click();
    });
    expect(settlingAll()).toBe(true);
    chosen.threads = [];
    show();
    expect(settlingAll()).toBe(false);
  },
);
