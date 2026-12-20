// @vitest-environment happy-dom
// Spec: Johannes, 19 Nov 09:44: "there is still redundant stuff in the run threads views": an agent step's result
// (#24) and a tool step's (#31) each showed "Proposed a change set." and the same change set's whole description. With
// no later review, the newest step output of a change set draws it; an earlier one is one line that links there,
// "Revised in entry N" where it recorded another revision. With a later review, everything stays as before (round 6).
// Each test renders the log as the Run page composes it and loads the change set through its API. Fictional data only.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Review } from "../../../api/content/reviewDecoders";
import { NO_FINDINGS } from "../../../api/content/mergeBlockDecoders";
import { getReview } from "../../../api/content/reviewsApi";
import type { HumanStepRequestedPayload, StepDisplayState, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { appPaths } from "../../../shared/routing/appPaths";
import WaitingStepView from "../page/currentStep/WaitingStepView";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { changeSetOutputs, changeSetReviews } from "./changeSetReviews";
import { entry, toolFinished, toolRequested } from "./logFixtures";
import { logView } from "./logBlocks";
import ThreadEntryView from "./ThreadEntryView";
import ToolStepBlockView from "./ToolStepBlockView";

vi.mock("../../../api/content/reviewsApi", () => ({ getReview: vi.fn() }));
// No run reports progress in these logs (the live progress slice, M4 P3).
vi.mock("../live/threadLiveContext", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useTurnProgress: () => undefined,
}));
vi.mock("./useApprovalPage", () => ({
  useApprovalTarget: () => ({ connectorId: null, pc: null, pageServed: false, elsewhere: false }),
}));
// An edit step's view draws its item's editor and none of the step's other inputs (EditStepView, ADR-0031 D2).
vi.mock("../page/currentStep/EditStepView", () => ({ default: () => "the item's editor" }));

const RUN = "fictional-run";
const DESCRIBED = "Drafted questions on the fictional register.";

/** The change set's review as module B answers it: its current content, whichever entry asks. */
const REVIEW = {
  reviewSubject: null,
  changeSet: {
    changeSetId: "change-1",
    projectId: "fictional-project",
    title: "Drafted questions",
    description: DESCRIBED,
    state: "open",
    openedBy: "agent",
    openedAt: "2026-11-19T09:00:00Z",
    history: [],
    originThreadEntries: [],
  },
  head: "head-2",
  items: [],
  checks: null,
  conflictCheck: null,
  mergeBlocks: { shapeViolations: { ...NO_FINDINGS, nonBlocking: NO_FINDINGS } },
  summary: { coverage: [], uncovered: [], callerCurates: [], callerCovered: [], callerOwnWork: [] },
} as unknown as Review;

const changeSet = (head: string) => ({
  output_kind: "change_set",
  change_set_id: "change-1",
  head,
  collection: "project_content",
});

/** A step's result that is `change-1` at `head`. */
const made = (number: number, turnId: string, head: string): ThreadEntry =>
  entry(number, {
    kind: "step_output",
    turn_id: turnId,
    part: "proposal",
    output: changeSet(head),
  } as unknown as ThreadEntry["payload"]);

/** A tool step from `requested` to `finished`, whose result `output` is `change-1` at `head`. */
const toolStep = (requested: number, output: number, finished: number, head: string): ThreadEntry[] => [
  toolRequested(requested, `tool-${String(requested)}`),
  made(output, `tool-${String(requested)}`, head),
  toolFinished(finished, `tool-${String(requested)}`, "completed", [output]),
];

let container: HTMLDivElement;
let root: ReturnType<typeof createRoot>;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(getReview).mockResolvedValue(REVIEW);
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
});

/**
 * The Run page's log, its context as `ThreadView` builds it from the entries held; the request `inStep` waits in the
 * current step, which reads its inputs' entries (`outputsInStep`).
 */
async function page(entries: readonly ThreadEntry[], inStep: number | null = null): Promise<void> {
  const reviews = changeSetReviews(entries);
  const view = logView(entries);
  const waiting = entries.find((candidate) => candidate.number === inStep);
  const request = waiting?.payload.kind === "human_step_requested" ? waiting.payload : null;
  const outputsInStep = new Set(request === null ? [] : request.inputs.flatMap((input) => input.from_entry ?? []));
  const viewer = {
    actions: [
      { action: "answer_request", target: String(inStep), refusal: null },
      { action: "request_reply", target: null, refusal: null },
    ],
  };
  const projection = {
    open_human_step:
      inStep === null
        ? null
        : { request_entry: inStep, step_key: "edit", response_kind: "propose_change", audience: "host" },
  };
  const context = {
    threadId: RUN,
    overview: { projectId: "fictional-project", viewer, projection, host: "host", waitingForSender: [] },
    nameOf: () => "Hanna",
    currentUserId: "viewer",
    viewerIsHost: true,
    highlightedEntry: null,
    onForkAt: null,
    forks: null,
    openHumanStepEntry: inStep,
    requestInStep: inStep,
    supersededRequests: new Set<number>(),
    outputsInStep,
    openRuns: new Map<string, StepDisplayState>(),
    currentStep: { current: null },
    stepName: (stepKey: string | null) => stepKey ?? "",
    changeSetReviewAt: (changeSetId: string, after?: number) =>
      (reviews.get(changeSetId) ?? []).find((review) => after === undefined || review > after) ?? null,
    changeSetOutputAt: (changeSetId: string) => changeSetOutputs(entries).get(changeSetId) ?? null,
  } as unknown as ThreadContextValue;
  const log = view.blocks.map((block) => {
    if (block.kind === "toolStep") return createElement(ToolStepBlockView, { key: block.request.number, block });
    if (block.kind !== "entry") return null;
    return createElement(ThreadEntryView, {
      key: block.entry.number,
      entry: block.entry,
      turnStep: null,
      reviewed: view.reviewed.get(block.entry.number),
    });
  });
  const step =
    waiting === undefined || request === null
      ? null
      : createElement(
          "section",
          { "data-current-step": "" },
          createElement(WaitingStepView, { entry: waiting, payload: request }),
        );
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(ThreadContext.Provider, { value: context }, createElement("ol", null, log), step),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

const count = (part: string) => container.textContent.split(part).length - 1;
const inEntry = (number: number) => container.querySelector(`#entry-${String(number)}`);
/** A tool step's block, by the entry that finished it; a link to one of its outputs opens its Details there. */
const inBlock = (finished: number) => container.querySelector(`[data-entry="${String(finished)}"]`);
const linkIn = (place: Element | null, words: string) =>
  [...(place?.querySelectorAll("a") ?? [])].find((anchor) => anchor.textContent === words);

it("shows his example's change set once, at the tool step's result, and the agent's result links there", async () => {
  await page([made(24, "draft", "head-1"), ...toolStep(29, 30, 31, "head-2")]);

  expect(count(DESCRIBED)).toBe(1);
  expect(inBlock(31)?.textContent).toContain(DESCRIBED);
  expect(linkIn(inEntry(24), i18n.t("threads.output.revisedIn", { entry: 30 }))?.getAttribute("href")).toBe(
    appPaths.thread(RUN, 30),
  );
  // leaves a tool step's result a line inside its block when a later step's output shows the change set.
  await page([...toolStep(29, 30, 31, "head-1"), made(40, "polish", "head-1")]);

  expect(count(DESCRIBED)).toBe(1);
  expect(inEntry(40)?.textContent).toContain(DESCRIBED);
  expect(linkIn(inBlock(31), i18n.t("threads.output.shownIn", { entry: 40 }))?.getAttribute("href")).toBe(
    appPaths.thread(RUN, 40),
  );
});

it("shows a change set three steps made once, at the newest; each earlier one says whether it was revised since", async () => {
  await page([made(24, "draft", "head-1"), ...toolStep(29, 30, 31, "head-2"), made(40, "polish", "head-2")]);

  expect(count(DESCRIBED)).toBe(1);
  expect(inEntry(40)?.textContent).toContain(DESCRIBED);
  expect(linkIn(inEntry(24), i18n.t("threads.output.revisedIn", { entry: 40 }))?.getAttribute("href")).toBe(
    appPaths.thread(RUN, 40),
  );
  expect(linkIn(inBlock(31), i18n.t("threads.output.shownIn", { entry: 40 }))?.getAttribute("href")).toBe(
    appPaths.thread(RUN, 40),
  );
});

// Round 6 stays: a later review draws the change set, and every step that made it links to that review.
it("leaves every output of a change set a line to a later review that reads it, as before", async () => {
  const review = entry(50, {
    kind: "human_step_requested",
    step: "review@1",
    step_key: "review",
    instructions: "Look at the questions.",
    inputs: [
      { slot: "questions", label: "Questions", from_entry: 30, part: null, text: "", value: changeSet("head-2") },
    ],
    response: { kind: "review_output", input: "questions", comment: "optional" },
  } as unknown as HumanStepRequestedPayload);
  await page([made(24, "draft", "head-1"), ...toolStep(29, 30, 31, "head-2"), review]);

  expect(count(DESCRIBED)).toBe(1);
  expect(inEntry(50)?.textContent).toContain(DESCRIBED);
  for (const maker of [inEntry(24), inBlock(31)]) {
    expect(linkIn(maker, i18n.t("threads.output.reviewedIn", { entry: 50 }))?.getAttribute("href")).toBe(
      appPaths.thread(RUN, 50),
    );
  }
});

// The fix check on bc14b1d76, P2: #24 and #31 made the same change set; a waiting edit step reads #31 as one of its inputs,
// so #31 is a line to the current step, whose view draws only the item's editor. A line from #24 to the current step left
// the change set drawn nowhere; #24 draws it, as before.
it("keeps an earlier output drawn where the current step reads the newest one, which not every step draws", async () => {
  const edit = entry(40, {
    kind: "human_step_requested",
    step: "edit@1",
    step_key: "edit",
    instructions: "Edit the item.",
    inputs: [
      { slot: "item", label: "Item", from_entry: null, part: null, text: "fictional-item@1", value: null },
      { slot: "draft", label: "Draft", from_entry: 31, part: null, text: "", value: changeSet("head-2") },
    ],
    response: { kind: "propose_change", input: "item" },
  } as unknown as HumanStepRequestedPayload);
  await page([made(24, "draft", "head-2"), made(31, "polish", "head-2"), edit], 40);

  expect(container.querySelector("[data-current-step]")?.textContent).toContain("the item's editor");
  expect(inEntry(24)?.textContent).toContain(DESCRIBED);
  expect(count(DESCRIBED)).toBe(1);
});

// Spec: the 14 Dec image check (N39, N49): after a send-back, the first proposal (#6) said "Reviewed in entry 22 ↑", the
// revision's review, with an arrow up at an entry below. Each output links to the first review after it, down the page.
it("links each proposal to the first review after it, down the page", async () => {
  const reviewAt = (number: number, from: number, head: string) =>
    entry(number, {
      kind: "human_step_requested",
      step: "review@1",
      step_key: "review",
      instructions: "Look at the change.",
      inputs: [
        {
          slot: "change_set",
          label: "Proposed changes",
          from_entry: from,
          part: null,
          text: "",
          value: changeSet(head),
        },
      ],
      response: { kind: "review_output", input: "change_set", comment: "optional" },
    } as unknown as HumanStepRequestedPayload);
  await page([
    made(6, "propose-1", "head-1"),
    reviewAt(12, 6, "head-1"),
    made(16, "propose-2", "head-2"),
    reviewAt(22, 16, "head-2"),
  ]);

  const first = linkIn(inEntry(6), i18n.t("threads.output.reviewedIn", { entry: 12 }));
  expect(first?.getAttribute("href")).toBe(appPaths.thread(RUN, 12));
  expect(first?.className).toContain("app-link-cue-down");
  expect(linkIn(inEntry(16), i18n.t("threads.output.reviewedIn", { entry: 22 }))?.getAttribute("href")).toBe(
    appPaths.thread(RUN, 22),
  );
});
