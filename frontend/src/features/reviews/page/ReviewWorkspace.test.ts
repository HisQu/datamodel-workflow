// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { UnitsAndMarks } from "../../../api/content/curationApi";
import type { ChangeSetState, ReviewSubject } from "../../../api/content/reviewDecoders";
import ReviewWorkspace, { type ReviewPlace } from "./ReviewWorkspace";

interface FictionalReview { subject: ReviewSubject | null; state: ChangeSetState }

const { redirect, review, pending, pane, may, loaded } = vi.hoisted(() => {
  const shown: FictionalReview = { subject: null, state: "open" };
  return {
    redirect: vi.fn(),
    review: shown,
    pending: () => new Promise<never>(() => undefined),
    pane: { query: "unit=item:core" },
    may: { comment: true },
    loaded: { units: null as UnitsAndMarks | null },
  };
});

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../shell/workspace", () => ({ usePaneQuery: () => [new URLSearchParams(pane.query), vi.fn()], usePaneRedirect: () => redirect, useWorkspace: () => ({ isActive: true }) }));
vi.mock("../../../api/content/reviewsApi", async () => {
  const fixtures = await import("../state/reviewFixtures");
  return {
    getReview: () => {
      const base = fixtures.fictionalReview({ reviewSubject: review.subject });
      return Promise.resolve({ ...base, changeSet: { ...base.changeSet, state: review.state } });
    },
  };
});
vi.mock("../../../api/content/curationApi", () => ({ getCandidates: pending, getUnits: () => (loaded.units === null ? pending() : Promise.resolve(loaded.units)), markUnit: vi.fn() }));
vi.mock("../../../api/content/discussionsApi", () => ({ getReviewDiscussion: pending }));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({ listReviewRequests: pending }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({}), chosenProjectPermits: (_projects: unknown, action: string) => action !== "comment" || may.comment }));
vi.mock("../../threads/data/useMemberNames", () => ({ useMemberNames: () => ({ currentUserId: "u", nameOf: (id: string) => id, members: [] }) }));
vi.mock("../state/useReviewPresence", () => ({ useReviewPresence: () => ({ present: [], newHead: false }) }));
vi.mock("./ReviewHeader", () => ({ default: () => "header" }));
vi.mock("./DecisionBar", () => ({ default: () => "decision" }));
vi.mock("../context/PresenceBar", () => ({ default: () => null }));
vi.mock("../decide/DownloadMenu", () => ({ default: () => null }));
vi.mock("../focus/FocusPane", () => ({ default: ({ canMark }: { canMark: boolean }) => `focus canMark=${String(canMark)} ` }));
vi.mock("../context/ContextPane", () => ({ default: ({ canMark }: { canMark: boolean }) => `context canMark=${String(canMark)} ` }));

let container: HTMLDivElement;
let root: Root;

async function show(place: ReviewPlace): Promise<void> {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ReviewWorkspace, { changeSetId: "cs", place })));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  redirect.mockClear();
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  pane.query = "unit=item:core";
  may.comment = true;
  loaded.units = null;
  vi.unstubAllGlobals();
});

it("hands an old review address over to the Thread step that decides it, keeping the unit (ADR-0031 D4)", async () => {
  review.subject = { threadId: "thread-1", stepKey: "review" };
  await show({ kind: "address" });
  expect(redirect).toHaveBeenCalledWith("/threads/thread-1?step=review&unit=item%3Acore");
  expect(container.textContent).not.toContain("decision");
});

it("keeps a decided change set's review at its address, where its settled step is no longer shown", async () => {
  review.subject = { threadId: "thread-1", stepKey: "review" };
  review.state = "merged";
  await show({ kind: "address" });
  review.state = "open";
  expect(redirect).not.toHaveBeenCalled();
  expect(container.textContent).toContain("reviews.inThread.decidedIn");
});

it("reviews a change set made outside any Workflow at its address, until ensured review Threads exist", async () => {
  review.subject = null;
  await show({ kind: "address" });
  expect(redirect).not.toHaveBeenCalled();
  expect(container.textContent).toContain("decision");
});

it("in a fork, names the owning Thread instead of offering an answer that would be refused", async () => {
  review.subject = { threadId: "thread-1", stepKey: "review" };
  await show({ kind: "step", threadId: "fork-of-thread-1" });
  expect(container.textContent).toContain("reviews.inThread.elsewhere");
  expect(container.textContent).not.toContain("decision");
});

const CONVERSATION: UnitsAndMarks = {
  head: "h1",
  units: [{ key: "conversation", kind: "conversation", digest: "d", items: [], change: null, term: null, addedTriples: [], removedTriples: [], addedCount: 0, removedCount: 0 }],
  marks: [],
};

it("offers no mark on the conversation to someone who can't comment, as the server refuses it (W-09f, Sol r1 S1)", async () => {
  review.subject = null;
  pane.query = "unit=conversation";
  loaded.units = CONVERSATION;
  may.comment = false;
  await show({ kind: "address" });
  // So FocusPane shows no mark buttons and ContextPane hides its empty Marks section.
  expect(container.textContent).toContain("focus canMark=false");
  expect(container.textContent).toContain("context canMark=false");
});

it("offers the mark on the conversation to someone who may comment", async () => {
  review.subject = null;
  pane.query = "unit=conversation";
  loaded.units = CONVERSATION;
  await show({ kind: "address" });
  expect(container.textContent).toContain("focus canMark=true");
  expect(container.textContent).toContain("context canMark=true");
});
