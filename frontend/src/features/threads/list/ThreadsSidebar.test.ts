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

const { chosen, prepare, retry } = vi.hoisted(() => {
  const chosen: {
    core: boolean; mayPropose: boolean; failed: boolean; threads: ThreadSummary[];
    placements: Map<string, ThreadPlacement>; waiting: InboxEntry[]; names: Record<string, string>;
  } = { core: false, mayPropose: true, failed: false, threads: [], placements: new Map(), waiting: [], names: {} };
  return { chosen, prepare: vi.fn(), retry: vi.fn() };
});

vi.mock("react-i18next", async () => {
  const { createElement: element } = await import("react");
  return {
    useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
    Trans: ({ i18nKey, components }: { i18nKey: string; components?: Record<string, ReactNode> }) => element("span", null, i18nKey, ...Object.values(components ?? {})),
  };
});
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({
    selectedProjectId: "project",
    selectedProject: chosen.failed
      ? { status: "failed", error: { kind: "serverUnreachable" } }
      : { status: "loaded", value: { project: { projectId: "project", name: "Fictional", installationOwned: chosen.core, basis: null }, decisions: new Map() } },
    refreshSelectedProject: retry,
  }),
  chosenProjectDecision: (_projects: unknown, action: string) => (action === "propose_change" && chosen.mayPropose
    ? { refusal: null, concern: null, remedy: null, projectId: "project" }
    : { refusal: "missing_permission", concern: "viewer", remedy: null, projectId: "project" }),
}));
vi.mock("../prepare/useThreadPreparation", () => ({ useThreadPreparation: () => ({ prepare }) }));
vi.mock("../../../projects/members/useMemberNames", () => ({ useMemberNames: () => ({ members: [], currentUserId: "ada", nameOf: (id: string) => chosen.names[id] ?? id }) }));
vi.mock("../data/useProjectThreads", () => ({ useProjectThreads: () => ({ state: { status: "loaded", value: chosen.threads }, reload: vi.fn() }) }));
vi.mock("../data/useThreadPlacements", () => ({ useThreadPlacements: () => ({ byThread: chosen.placements, now: 0, error: null, place: vi.fn(), drop: vi.fn() }) }));
vi.mock("../../reviews", () => ({
  revalidateReviewInbox: vi.fn(), reviewAddress: () => appPaths.review("shared-proposal"),
  useReviewInbox: () => ({ status: "loaded", value: {
    waitingForMe: chosen.waiting, sentBackToMe: [], myOpenProposals: [], knowledgeData: { waitingForMe: [], myProposals: [] },
  } satisfies Inbox }),
}));
vi.mock("../hosting/HostOfferInbox", () => ({ default: () => null }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  chosen.core = false;
  chosen.mayPropose = true;
  chosen.failed = false;
  chosen.threads = [];
  chosen.placements.clear();
  chosen.waiting = [];
  chosen.names = { ada: "Ada", bo: "Bo", cy: "Cy" };
  localStorage.clear();
  prepare.mockClear();
  retry.mockClear();
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
});

function show(path = "/") {
  act(() => { root.render(withWorkspace(createElement(MemoryRouter, { initialEntries: [path] }, createElement(ThreadsSidebar)))); });
}

function newThreadButton(): HTMLButtonElement | undefined {
  return [...host.querySelectorAll("button")].find((element) => element.textContent.includes("threads.prepare.run.newThread"));
}

it("keeps New Thread in the read-only DMW core, unavailable, with the core's reason for screen readers and on focus (F107)", () => {
  chosen.core = true;
  chosen.mayPropose = false;
  show();
  const button = newThreadButton();
  expect(button?.getAttribute("aria-disabled")).toBe("true");
  const reason = host.querySelector(`[id="${button?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toContain("threads.start.coreReadOnly");
  act(() => { button?.click(); });
  expect(prepare).not.toHaveBeenCalled();
});

// Spec: GS-8: where a permission is missing, the served decision says why, not a role.
it("says why from the served decision when the person may not start Threads", () => {
  chosen.mayPropose = false;
  show();
  const reason = host.querySelector(`[id="${newThreadButton()?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toContain("refusals.missing_permission");
  act(() => { newThreadButton()?.click(); });
  expect(prepare).not.toHaveBeenCalled();
});

// Spec: #237 (Patrick): New Run keeps the page it starts from; it is the preparation's context, so it opens beside it.
it("starts a new Thread in the Thread view's preparation, as the one entry (F110), with the page it starts from as its context", () => {
  show();
  const button = newThreadButton();
  expect(button?.hasAttribute("aria-disabled")).toBe(false);
  act(() => { button?.click(); });
  expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ kind: "run", projectId: "project", returnTo: expect.stringMatching(/^\//) as unknown, workflow: null }), { placement: "newTab" });
});

it("says when the project couldn't be read, with a retry, instead of hiding New Thread (Sol r1 S1)", () => {
  chosen.failed = true;
  show();
  const retryButton = [...host.querySelectorAll("button")].find((element) => element !== host.querySelector("button[aria-expanded]"));
  expect(retryButton).toBeDefined();
  act(() => { retryButton?.click(); });
  expect(retry).toHaveBeenCalled();
});

// Spec: P4; Johannes, 5 Nov 15:35: Shared groups by person, including their waiting Runs;
// one row per Run (IM-THREADS), selected rows accessible while collapsed, explicit pins retained.
it.each([false, true])("groups shared waiting Runs by host ID, even with equal names (%s)", (sameName) => {
  if (sameName) chosen.names["cy"] = "Bo";
  chosen.threads = ["mine", "bo-review", "bo-other", "cy-run", "cy-pin"].map((threadId, index) => ({
    threadId, projectId: "project", title: threadId, host: index === 0 ? "ada" : index < 3 ? "bo" : "cy",
    state: "saved", attachedConnector: null, parent: null, canSettleOrSnooze: true,
    lastEntryNumber: 1, lastEntryAt: "2026-11-05T12:00:00Z", createdAt: `2026-11-05T12:00:0${index}Z`,
    latestTurnRequestedAt: null, latestTurnFinishedAt: null, latestPersonWrittenAt: null, subject: null,
    projection: { revision: 1, through_entry: 1, display_status: threadId === "bo-review" ? "ready" : "done" },
  }));
  chosen.placements.set("cy-pin", { pinnedAt: "2026-11-05T12:00:00Z" } as ThreadPlacement);
  chosen.waiting = [{
    review: {
      changeSet: { changeSetId: "shared-proposal", projectId: "project", title: "Review proposal", description: "",
        state: "open", openedBy: "bo", openedAt: "2026-11-05T12:00:00Z", history: [], originThreadEntries: ["bo-review#7"] },
      head: "head", touchedCount: 1, uncoveredCount: 1, checkStatus: null, conflictCounts: null,
      callerApprovedHead: false, lastDecisionAt: null, reviewSubject: null,
    },
    toApprove: true, requests: [], openCandidateCount: 0, sentBack: null,
  }];
  show(appPaths.thread("bo-review"));
  const shared = [...host.querySelectorAll("button")].find((button) => button.textContent.includes("threads.list.placement.shared"));
  expect(shared?.getAttribute("aria-expanded")).toBe("false");
  expect(shared?.parentElement?.querySelector(`a[href="${appPaths.thread("bo-review")}"]`)?.getAttribute("aria-current")).toBe("page");
  expect(host.querySelectorAll(`a[href="${appPaths.thread("bo-review")}"]`)).toHaveLength(1);
  expect(host.textContent).not.toContain("Review proposal");
  expect(host.querySelectorAll(`a[href="${appPaths.thread("cy-pin")}"]`)).toHaveLength(1);
  act(() => { shared?.click(); });
  const groups = [...(shared?.parentElement?.querySelectorAll<HTMLButtonElement>("button[aria-expanded]") ?? [])].filter((button) => button !== shared);
  expect(groups.map((button) => button.textContent)).toEqual(sameName ? ["Bo", "Bo"] : ["Cy", "Bo"]);
  const bo = groups[1];
  expect(bo?.getAttribute("aria-expanded")).toBe("false");
  expect(bo?.parentElement?.textContent).toContain("threads.status.input.label");
  for (const group of groups) act(() => { group.click(); });
  expect([...(bo?.parentElement?.querySelectorAll("a") ?? [])].map((row) => row.textContent)).toEqual([
    expect.stringContaining("bo-other"), expect.stringContaining("bo-review"),
  ]);
  expect(host.querySelectorAll("a")).toHaveLength(5);
  // Collapse only Cy: the same display name must not merge host groups or their stored state.
  act(() => { groups[0]?.click(); });
  expect(host.querySelector(`a[href="${appPaths.thread("cy-run")}"]`)).toBeNull();
  expect(host.querySelector(`a[href="${appPaths.thread("bo-other")}"]`)).not.toBeNull();
});
