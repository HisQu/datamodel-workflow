// @vitest-environment happy-dom
import i18next from "i18next";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import type { ChangeSetState, ReviewSubject } from "../../../api/content/reviewDecoders";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import ReviewPage from "./ReviewPage";

// Spec: ADR-0031 D4: `/reviews/<change set>` leads to the owning Thread and step. The review stays at its
// address, whole, for whoever that Run can't show it to: a reader without "See others' Runs" (accounts.md
// GS-2), a removed Run, one that went on to another Workflow, or one whose step does not ask this viewer
// about this change set.

/** The served review as far as the page reads it, by the API's own schema. */
interface ServedReview extends Pick<ApiSchema<"ReviewViewBody">, "review_subject"> {
  review: { change_set: Pick<ApiSchema<"ReviewViewBody">["review"]["change_set"], "state"> };
}
interface Served {
  subject: ReviewSubject | null;
  run: Partial<ThreadOverview> | null;
  state: ChangeSetState;
  /** Why module C's step refuses every decision; `null` while it takes them. */
  refusal: "step_not_answerable" | null;
}
const served = vi.hoisted((): Served => ({ subject: null, run: null, state: "open", refusal: null }));

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/content/reviewsApi", async (original) => {
  const { fictionalReview, servedActions } = await import("../state/reviewFixtures");
  const base = fictionalReview();
  return {
    ...(await original<object>()),
    getReview: () =>
      Promise.resolve({
        ...base,
        reviewSubject: served.subject,
        actions: servedActions({
          approve: served.refusal,
          request_changes: served.refusal,
          scrap: served.refusal,
          merge: served.refusal,
        }),
        changeSet: { ...base.changeSet, state: served.state },
      }),
  };
});
// The one read that asks where the change set is decided, as the server answers it.
vi.mock("../../../api/http/httpClient", async (original) => ({
  ...(await original<object>()),
  requestJson: ({ path, decodeResponse }: { path: string; decodeResponse: (body: unknown) => unknown }) => {
    if (!path.endsWith("/review?merge_blocks=false")) return new Promise(() => undefined);
    const { subject } = served;
    const review_subject = subject === null ? null : { thread_id: subject.threadId, step_key: subject.stepKey };
    const body: ServedReview = { review_subject, review: { change_set: { state: served.state } } };
    return Promise.resolve(decodeResponse(body));
  },
}));
vi.mock("../../../api/threads/threadsApi", async (original) => ({
  ...(await original<object>()),
  readThread: () =>
    served.run === null ? Promise.reject(new Error("404 thread not found")) : Promise.resolve(served.run),
}));
const pending = vi.hoisted(() => () => new Promise<never>(() => undefined));
const UNIT = vi.hoisted(() => ({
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
}));
vi.mock("../../../api/content/curationApi", () => ({
  getCandidates: pending,
  getUnits: () => Promise.resolve({ head: "h1", units: [UNIT], marks: [] }),
}));
vi.mock("../../../api/content/discussionsApi", () => ({ getReviewDiscussion: pending, getDiscussion: pending }));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({ listReviewRequests: pending }));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ currentUserId: "u", nameOf: (id: string) => id, members: [] }),
}));
vi.mock("../../../projects/projectContext", async (original) => ({
  ...(await original<object>()),
  useProjects: () => ({ projects: { status: "loading" }, selectedProjectId: null, decisions: new Map() }),
}));
// The unit in focus has its own tests; here the review around it is what must stay.
vi.mock("../focus/FocusPane", () => ({ default: () => "focus" }));
vi.mock("../state/useReviewPresence", () => ({ useReviewPresence: () => ({ present: [], newHead: false }) }));

/** The Run whose step `review` waits for this viewer's decision on `change-1`, but for what `facts` say. */
function run(facts: {
  asks?: object | null;
  refusal?: string | null;
  steps?: readonly object[];
  current?: string;
  shown?: string;
}): Partial<ThreadOverview> {
  const { asks, refusal = null, steps, current = "review", shown = "input" } = facts;
  return {
    workflow: "workflow-1@a",
    projection: {
      current_step: { step_key: current, display_state: shown },
      open_human_step:
        asks === undefined
          ? { step_key: "review", request_entry: 7, change_set_id: "change-1", workflow_left: false }
          : asks,
    },
    detail: { steps: steps ?? [{ step_key: "review", progress: "in_progress", display_state: "input" }] },
    viewer: { actions: [{ action: "answer_request", target: "7", refusal }] },
  } as unknown as Partial<ThreadOverview>;
}

let container: HTMLDivElement;
let root: Root;

/** Opens the change set's old address, focused on one unit; answers where the tab stands then. */
async function open(): Promise<string> {
  const router = createMemoryRouter(
    [
      { path: "/reviews/:changeSetId", element: createElement(ReviewPage) },
      { path: "*", element: "the Run" },
    ],
    { initialEntries: ["/reviews/change-1?unit=item%3Acore"] },
  );
  await act(async () => {
    root.render(withWorkspace(createElement(RouterProvider, { router }), router));
    await Promise.resolve();
  });
  await vi.waitFor(async () => {
    await act(async () => {
      await Promise.resolve();
    });
    expect(container.textContent).toMatch(/the Run|reviews\.curation\.columns/);
  });
  return router.state.location.pathname + router.state.location.search;
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  Object.assign(served, { subject: { threadId: "thread-1", stepKey: "review" }, state: "open", refusal: null });
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

it("leads to the Run whose step asks the viewer about the change set, at the unit in focus", async () => {
  served.run = run({});
  const place = new URL(await open(), "http://dmw.invalid");
  expect(place.pathname).toBe("/threads/thread-1");
  expect(place.searchParams.get("step")).toBe("review");
  expect(place.searchParams.get("unit")).toBe("item:core");
});

it.each([
  ["the viewer can't read, or that is gone", null],
  ["that went on to a Workflow without the step", run({ asks: null, steps: [], current: "other" })],
  ["whose step waits without asking anything", run({ asks: null })],
  [
    "whose step now asks about another change set",
    run({ asks: { step_key: "review", request_entry: 7, change_set_id: "change-2", workflow_left: false } }),
  ],
  ["that takes no answer from the viewer", run({ refusal: "thread_closed" })],
  // A review asked for by its key before the step in between ran: the request waits, the Run shows that other step.
  ["that shows another step while the review waits", run({ current: "tidy", shown: "ready" })],
  ["that does not show the step as waiting for its answer", run({ shown: "running" })],
])("keeps the whole review at its address for a Run %s", async (_case, answered) => {
  served.run = answered;
  expect(await open()).toBe("/reviews/change-1?unit=item%3Acore");
  // The decision, the download and the review's panes, as for a change set no step decides.
  expect(container.querySelector('[aria-label="reviews.decisions.barLabel"]')).not.toBeNull();
  for (const text of [
    "reviews.merge.action",
    "reviews.curation.download.open",
    "reviews.curation.columns.outline",
    "reviews.curation.columns.context",
    "reviews.curation.context.decides",
  ])
    expect(container.textContent).toContain(text);
  // It is still open: nothing says it was decided.
  expect(container.textContent).not.toContain("reviews.inThread.decidedIn");
});

// Run again after its merge, the review step asks about the merged change set once more, which takes no decision.
it.each(["merged", "scrapped", "sent_back"] as const)(
  "keeps a %s change set's review at its address",
  async (state) => {
    served.state = state;
    served.run = run({});
    expect(await open()).toBe("/reviews/change-1?unit=item%3Acore");
  },
);

// Requests carry the language, so a new one reads most things again; where the review shows is asked once a visit.
it("moves nobody who reads the review here when the language changes", async () => {
  served.run = null;
  await open();
  served.run = run({});
  await act(async () => {
    i18next.emit("languageChanged", "de");
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(container.textContent).toContain("reviews.curation.columns.context");
});

it("keeps a change set no step decides at its address, reading no Run", async () => {
  served.subject = null;
  served.run = run({});
  expect(await open()).toBe("/reviews/change-1?unit=item%3Acore");
  expect(container.textContent).toContain("reviews.merge.action");
});

// Spec: a review whose step takes no decision now links its Run only where this viewer could read that Run.
it.each([
  ["links the Run it could read", run({ asks: null }), "/threads/thread-1"],
  ["links no Run it could not read", null, undefined],
])("says a review can't be decided now and %s", async (_case, answered, link) => {
  served.refusal = "step_not_answerable";
  served.run = answered;
  await open();
  const bar = container.querySelector('[aria-label="reviews.decisions.barLabel"]');
  expect(bar?.textContent).toContain("refusals.step_not_answerable");
  expect(bar?.querySelector("a")?.getAttribute("href")).toBe(link);
});
