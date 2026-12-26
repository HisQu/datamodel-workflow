// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { markUnit } from "../../../api/content/curationApi";
import type { ReviewActionName, ReviewRefusal } from "../../../api/content/reviewActions";
import type { ChangeSetState, ReviewSubject } from "../../../api/content/reviewDecoders";
import { RunMarginsContext, type RunMargins } from "../../threads";
import ReviewWorkspace, { type ReviewPlace } from "./ReviewWorkspace";

interface FictionalReview {
  subject: ReviewSubject | null;
  state: ChangeSetState;
  refused: Partial<Record<ReviewActionName, ReviewRefusal>>;
  units: boolean;
  unitsHead: string;
  fails: boolean;
  blocked: boolean;
  imports: boolean;
}

const { redirect, review, unit, pending, focusMounts } = vi.hoisted(() => {
  const shown: FictionalReview = {
    subject: null,
    state: "open",
    refused: {},
    units: false,
    unitsHead: "h1",
    fails: false,
    blocked: false,
    imports: false,
  };
  const unit = {
    key: "item:core",
    kind: "item",
    digest: "d",
    items: [{ kind: "ontology_module", itemId: "core" }],
    change: null,
    term: null,
    termKind: null,
    addedTriples: [],
    removedTriples: [],
    addedCount: 0,
    removedCount: 0,
    bulkRefusal: null,
  };
  return {
    redirect: vi.fn(),
    review: shown,
    unit,
    pending: () => new Promise<never>(() => undefined),
    focusMounts: { count: 0 },
  };
});

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../shell/workspace", async (original) => ({
  ...(await original()),
  usePaneQuery: () => [new URLSearchParams("unit=item:core"), vi.fn()],
  usePaneRedirect: () => redirect,
  useWorkspace: () => ({ isActive: true }),
}));
vi.mock("../../../api/content/reviewsApi", async () => {
  const fixtures = await import("../state/reviewFixtures");
  return {
    getReview: () => {
      if (review.fails) return Promise.reject(new Error("the review could not be read"));
      const base = review.blocked
        ? fixtures.fictionalBlockedReview()
        : fixtures.fictionalReview({ actions: fixtures.servedActions(review.refused) });
      const moduleUpdates = review.imports
        ? [
            {
              module: "core",
              name: "Fictional core",
              itemVersion: null,
              repository: "https://example.org/fictional/model.git",
              oldRef: "main",
              ref: "main",
              oldCommit: "a".repeat(40),
              newCommit: "b".repeat(40),
              oldRelease: "1.0.0",
              newRelease: "2.0.0",
              oldLicence: null,
              licence: null,
            },
          ]
        : [];
      return Promise.resolve({
        ...base,
        moduleUpdates,
        reviewSubject: review.subject,
        changeSet: { ...base.changeSet, state: review.state, originThreadEntries: ["thread-1#4"] },
      });
    },
  };
});
vi.mock("../../../api/content/curationApi", () => ({
  getCandidates: pending,
  getUnits: () => (review.units ? Promise.resolve({ head: review.unitsHead, units: [unit], marks: [] }) : pending()),
  markUnit: vi.fn(),
}));
vi.mock("../../../api/content/discussionsApi", () => ({ getReviewDiscussion: pending }));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({ listReviewRequests: pending }));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ currentUserId: "u", nameOf: (id: string) => id, members: [] }),
}));
vi.mock("../state/useReviewPresence", () => ({ useReviewPresence: () => ({ present: [], newHead: false }) }));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ projects: { status: "loaded", value: [{ projectId: "p", name: "Fictional Register" }] } }),
}));
vi.mock("../context/PresenceBar", () => ({ default: () => null }));
vi.mock("../outline/OutlinePane", () => ({ default: () => "outline" }));
vi.mock("../focus/FocusPane", async () => {
  const { useEffect } = await import("react");
  return {
    default: function FocusPane(pane: { canEdit: boolean; canMark: boolean; canMarkInBulk: boolean }) {
      // Counts its mounts: a remount would lose what the person is typing in it.
      useEffect(() => {
        focusMounts.count += 1;
      }, []);
      const bulk = pane.canMarkInBulk ? "bulk:offered" : "bulk:withheld";
      return `${pane.canEdit ? "focus:edit" : "focus:read"} ${bulk} ${pane.canMark ? "one:offered" : "one:withheld"}`;
    },
  };
});
vi.mock("../context/ContextPane", () => ({
  default: ({ canAsk }: { canAsk: boolean }) => (canAsk ? "context:ask" : "context:quiet"),
}));

let container: HTMLDivElement;
let root: Root;

async function show(place: ReviewPlace, margins: RunMargins | null = null): Promise<void> {
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(
            RunMarginsContext.Provider,
            { value: margins },
            createElement(ReviewWorkspace, { changeSetId: "cs", place }),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  redirect.mockClear();
  review.blocked = false;
  review.imports = false;
  container = document.createElement("div");
  root = createRoot(container);
});

// Spec: P2 / Johannes, 5 Nov 17:01: one blocking sentence; the Run opens on the review and its actions,
// with metadata and downloads preserved in a fold. Real DecisionBar and MergeBlocksNotice catch the duplicate. The bar
// says what to do now first, and the reasons it points to follow it (IM-DATA-MODEL, 3 Dec; Sol r1).
it("says the block once, before its reasons, and folds Run context while keeping the decision available", async () => {
  review.subject = { threadId: "thread-1", stepKey: "review" };
  review.blocked = true;
  review.units = true;
  await show({ kind: "step", threadId: "thread-1" });
  review.units = false;
  expect(container.textContent.match(/reviews\.decisions\.next\.blocked/g)).toHaveLength(1);
  expect(container.textContent.indexOf("reviews.decisions.next.blocked")).toBeLessThan(
    container.textContent.indexOf("Name a diocese."),
  );
  const bar = container.querySelector('section[aria-label="reviews.decisions.barLabel"]');
  expect(bar?.closest("details")).toBeNull();
  expect(bar?.textContent).toContain("reviews.decisions.actions.request_changes");
  const header = container.querySelector("header");
  const fold = header?.closest("details");
  expect(fold).not.toBeNull();
  expect(fold?.open).toBe(false);
  expect(header?.querySelector("h4")?.textContent).toBe("Rename monks");
  // F7, 15 Dec: the step's header leads into the summary and the decision bar; the folded details follow, not precede.
  const summary = container.querySelector('section[aria-label="reviews.lead.label"]');
  expect(summary?.compareDocumentPosition(bar as Node)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  expect(bar?.compareDocumentPosition(fold as Node)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  for (const text of [
    "reviews.page.proposedByYou",
    "reviews.page.mergesInto",
    "reviews.page.savedFrom",
    "reviews.curation.download.open",
  ]) {
    expect(fold?.textContent).toContain(text);
  }
  await act(async () => {
    fold?.querySelector("summary")?.click();
    await Promise.resolve();
  });
  expect(fold?.open).toBe(true);
  await act(async () => {
    [...(fold?.querySelectorAll("button") ?? [])]
      .find((button) => button.textContent === "reviews.curation.download.open")
      ?.click();
    await Promise.resolve();
  });
  expect(fold?.textContent).toContain("reviews.curation.download.markdown");
});

// Spec: IM-DATA-MODEL, 3 Dec 11:08 ("the review page says first what to do now") and 16 Dec 18:50 ("The ontology import is
// blocked for daniel and it doesnt make sense"): on an import's review, what blocks the merge comes before where the
// import comes from and what depends on it.
it("puts what blocks an import's merge before where it comes from", async () => {
  review.subject = null;
  review.state = "open";
  review.blocked = true;
  review.imports = true;
  await show({ kind: "address" });
  const block = container.textContent.indexOf("reviews.mergeBlocks.inconsistent");
  const source = container.textContent.indexOf("reviews.firstLines.from");
  expect(block).toBeGreaterThan(-1);
  expect(source).toBeGreaterThan(block);
});

// Spec: P2: a standalone/address review retains its initial context.
it("keeps standalone context visible", async () => {
  review.subject = null;
  await show({ kind: "address" });
  const header = container.querySelector("header");
  expect(header?.querySelector("h2")?.textContent).toBe("Rename monks");
  expect(header?.closest("details")?.open ?? true).toBe(true);
  expect(header?.textContent).toContain("reviews.page.proposedByYou");
  expect(header?.textContent).toContain("reviews.page.mergesInto");
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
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

// Spec: SOT-02 slice 1b: editing and asking for a review follow the change set's own project, which refuses them here,
// whatever project the top bar shows.
it("offers editing and review requests by the change set's own project, not the one chosen above", async () => {
  review.subject = null;
  review.units = true;
  review.refused = { edit: "missing_permission", request_review: "missing_permission" };
  await show({ kind: "address" });
  review.units = false;
  review.refused = {};
  expect(container.textContent).toContain("focus:read");
  expect(container.textContent).toContain("context:quiet");
  expect(container.textContent).toContain("bulk:offered");
});

// Spec: SOT-02 slice 1c: a mark belongs to one head; units read at another head than the review offer none, one unit's
// or in bulk, by button or key, until both are read again: nobody marks a change they have not seen.
it.each([
  ["h1", "bulk:offered one:offered", 1],
  ["h0", "bulk:withheld one:withheld", 0],
])("offers marking only while the units (%s) and the review name one head", async (head, offer, marks) => {
  vi.mocked(markUnit).mockResolvedValue({ head, units: [], marks: [] } as never);
  Object.assign(review, { subject: null, units: true, unitsHead: head });
  await show({ kind: "address" });
  Object.assign(review, { units: false, unitsHead: "h1" });
  expect(container.textContent).toContain(offer);
  await act(async () => {
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "o" }));
    await Promise.resolve();
  });
  expect(markUnit).toHaveBeenCalledTimes(marks);
  vi.mocked(markUnit).mockReset();
});

// Spec: Johannes, 4 Nov: in a Run, "the two parts that are outside of the main thread go to its sides next to the thread
// element rendering that part": the outline into the Run page's left margin, the context into its right one; the
// decision and the overview stay in the Run's column.
it("in a Run's step, puts the outline and the context in the Run page's margins", async () => {
  review.subject = null;
  review.units = true;
  const margins = { left: document.createElement("div"), right: document.createElement("div") };
  await show({ kind: "step", threadId: "thread-1" }, margins);
  review.units = false;
  expect(margins.left.textContent).toContain("outline");
  expect(margins.right.textContent).toContain("context:");
  expect(container.textContent).toContain("decision");
  expect(container.textContent).toContain("focus:");
  expect(container.textContent).not.toContain("outline");
  expect(container.textContent).not.toContain("context:");
  // In a Run's step without margins, and on the review's own page, they stay beside the overview.
  for (const [place, marginsOffered] of [
    [{ kind: "step", threadId: "thread-1" }, false],
    [{ kind: "address" }, true],
  ] as const) {
    review.units = true;
    const unused = { left: document.createElement("div"), right: document.createElement("div") };
    await show(place, marginsOffered ? unused : null);
    review.units = false;
    expect(container.textContent).toContain("outline");
    expect(container.textContent).toContain("context:");
    expect(unused.left.textContent).toBe("");
    expect(unused.right.textContent).toBe("");
  }
});

// Spec: usability round 3, 4 Nov, P1: in a Run without room for margins, three panes in the column squeezed the review's
// overview to a strip. There the outline and the context start closed to their rails; on the review's own page and
// in a Run with margins they open as the viewer last left them (unchanged).
it("in a Run's step without margins, starts with the outline and the context closed to their rails", async () => {
  review.subject = null;
  review.units = true;
  await show({ kind: "step", threadId: "thread-1" });
  review.units = false;
  // A closed column shows its rail, the button that opens it, and hides its content.
  const rails = [...container.querySelectorAll("button.app-column-rail")];
  expect(rails).toHaveLength(2);
  expect(
    rails.every(
      (rail) =>
        container.querySelector(`[id="${rail.getAttribute("aria-controls") ?? ""}"]`)?.hasAttribute("hidden") === true,
    ),
  ).toBe(true);
});

// Spec: Sol review R5 (4 Nov): resizing the pane across the margins' cut-off, in either direction, keeps the review's
// focus mounted, so a note being typed there stays (the panes "keep their state when they move").
it("keeps the focus mounted when the Run's margins come and go", async () => {
  review.subject = null;
  review.units = true;
  const margins = { left: document.createElement("div"), right: document.createElement("div") };
  await show({ kind: "step", threadId: "thread-1" }, null);
  const mounted = focusMounts.count;
  await show({ kind: "step", threadId: "thread-1" }, margins);
  expect(margins.left.textContent).toContain("outline");
  await show({ kind: "step", threadId: "thread-1" }, null);
  review.units = false;
  expect(container.textContent).toContain("focus:");
  expect(focusMounts.count).toBe(mounted);
});

// Spec: usability round 4 (4 Nov), P2: at 1,277 and 1,440 px the message box covered the ends of the Outline and the
// Context in the page's margins. A pane in a margin ends above it (the Run page keeps its height in
// --run-composer-height; components.css .app-run-margin-pane).
it("ends the outline and the context above the message box when they sit in the Run page's margins", async () => {
  review.subject = null;
  review.units = true;
  const margins = { left: document.createElement("div"), right: document.createElement("div") };
  await show({ kind: "step", threadId: "thread-1" }, margins);
  review.units = false;
  expect(margins.left.querySelector(".app-run-margin-pane")).not.toBeNull();
  expect(margins.right.querySelector(".app-run-margin-pane")).not.toBeNull();
});

// Spec: usability round 5, P2-4 (4 Nov): "Open on the change in readable terms, with the annotations folded as its
// evidence. Keep the decision within reach." A Run's review step hands the review what the change was made from; the
// review draws it right under its decision, before its units, never at the end of a review that may run to 20,000 px.
it("draws a Run step's evidence right under its decision, before the review's units", async () => {
  review.subject = null;
  review.units = true;
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(
            RunMarginsContext.Provider,
            { value: null },
            createElement(ReviewWorkspace, {
              changeSetId: "cs",
              place: { kind: "step", threadId: "thread-1" },
              evidence: "made from",
            }),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  review.units = false;
  const text = container.textContent;
  expect(text.indexOf("decision")).toBeGreaterThan(-1);
  expect(text.indexOf("made from")).toBeGreaterThan(text.indexOf("decision"));
  expect(text.indexOf("outline")).toBeGreaterThan(text.indexOf("made from"));
});

// Spec: the orchestrator, 4 Nov 15:57: "In a fork the inputs must still show, as before." A fork's step can't answer the
// review it inherited (P3), and its log leaves the step's inputs to the step (F104): under the owner's link they stay.
it("in a fork, still draws the step's evidence under the link to the owning Thread", async () => {
  review.subject = { threadId: "thread-1", stepKey: "review" };
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(
            RunMarginsContext.Provider,
            { value: null },
            createElement(ReviewWorkspace, {
              changeSetId: "cs",
              place: { kind: "step", threadId: "fork-of-thread-1" },
              evidence: "made from",
            }),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  const text = container.textContent;
  expect(text).not.toContain("decision");
  expect(text.indexOf("made from")).toBeGreaterThan(text.indexOf("reviews.inThread.openOwner"));
});

// Spec: the orchestrator, 4 Nov 21:02 (b89; P2-4 open point 1, Sol R1 S2): while the review fails to load, the step's
// inputs, its evidence, still show, under the failure and its retry. While it only loads, nothing changes (15:57).
it("still draws a Run step's evidence under the failure when its review cannot be read", async () => {
  review.subject = null;
  review.fails = true;
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(
            RunMarginsContext.Provider,
            { value: null },
            createElement(ReviewWorkspace, {
              changeSetId: "cs",
              place: { kind: "step", threadId: "thread-1" },
              evidence: "made from",
            }),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  review.fails = false;
  const retry = container.querySelector("button");
  expect(retry).not.toBeNull();
  expect(container.textContent).not.toContain("decision");
  expect(container.textContent).toContain("made from");
  // The failure and its retry come first; the evidence follows them.
  expect(container.textContent.indexOf("made from")).toBeGreaterThan(
    container.textContent.indexOf(retry?.textContent ?? "\u0000"),
  );
});
