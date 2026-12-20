// @vitest-environment happy-dom
// Spec: F7 (the orchestrator, 15 Dec 00:45, on the owner's "focus is compeltely gone here"): a Run that waits at a step
// for the viewer opens with the step's top at the view's top, and it stays there while the step's content (a review)
// loads; the viewer's own scroll, click or key ends that at once. A Run whose agent or tool step works, and a viewer the
// step does not wait for, keep today's behaviour.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi, type MockInstance } from "vitest";
import type { ThreadOverview } from "../../../../api/threads/threadDecoders";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import CurrentStep from "./CurrentStep";
import { HOLD_STEP_TOP_MS, holdStepTop } from "./holdStepTop";
import type { StepFocusView } from "./useStepFocus";
import { useRunDraft } from "./useRunDraft";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("./WaitingStepView", () => ({ default: () => "the-waiting-view" }));
// The pane's address: none, unless a test opens the Run at an address that names the step.
const paneQuery = vi.hoisted(() => ({ current: "" }));
vi.mock("../../../../shell/workspace", () => ({
  useWorkspace: () => ({ open: vi.fn() }),
  usePaneQuery: () => [new URLSearchParams(paneQuery.current), vi.fn()],
}));
vi.mock("../../prepare", () => ({
  useThreadPreparation: () => ({ prepare: vi.fn() }),
  useNewThread: () => ({
    status: "may",
    decision: { refusal: null, concern: null, remedy: null, projectId: "fictional-project" },
  }),
  useHerePath: () => "/threads/thread-1",
  editIntent: vi.fn(),
}));
vi.mock("./useDraftStepPlan", () => ({ useDraftStepPlan: () => ({ plan: null, failed: null, retry: vi.fn() }) }));
vi.mock("../../stepPlans/usePromptParts", () => ({ usePromptParts: () => null }));

/** The step's content growing, as a review that loads does: each live observer hears it. */
const observers: { callback: () => void; live: boolean }[] = [];
class GrowingObserver {
  private readonly own: { callback: () => void; live: boolean };
  constructor(callback: () => void) {
    this.own = { callback, live: true };
    observers.push(this.own);
  }
  observe(): void {
    /* the test says when the step grows */
  }
  disconnect(): void {
    this.own.live = false;
  }
}
const grow = () =>
  act(async () => {
    for (const observer of observers.filter((candidate) => candidate.live)) observer.callback();
    await Promise.resolve();
  });
const nextFrame = () =>
  act(async () => {
    await new Promise((resolve) => {
      requestAnimationFrame(() => {
        resolve(undefined);
      });
    });
  });

const REQUEST = 63;
const answering = (refusal: string | null) => ({
  actions: [{ action: "answer_request", target: String(REQUEST), refusal }],
});
const overview = {
  threadId: "thread-1",
  workflow: "workflow@1",
  workflowActive: true,
  workflowCompleted: false,
  state: "live",
  host: "owner",
  needs: { connector: true, llm: true },
  projectId: "fictional-project",
  bindings: {},
  settings: { route: null },
  lastEntryNumber: REQUEST,
  viewer: answering(null),
} as unknown as ThreadOverview;
const context = (viewer: unknown) =>
  ({
    threadId: "thread-1",
    overview: { ...overview, viewer },
    viewerIsHost: true,
    mayWrite: true,
    openTurn: null,
    stepName: (key: string | null) => key ?? "",
    workflowName: "Fictional Workflow",
    currentStep: { current: null },
    highlightedEntry: null,
    logFollow: "held",
  }) as unknown as ThreadContextValue;
const request = {
  number: REQUEST,
  payload: {
    kind: "human_step_requested",
    step: "review@1",
    step_key: "review",
    instructions: "",
    inputs: [],
    translations: null,
    response: { kind: "text" },
  },
} as unknown as StepFocusView["waitingRequest"];
const human = { start: "automatic", number: "4", reads: [], step: { kind: "human", description: "" } } as never;
const agent = { start: "automatic", number: "2", reads: [], step: { kind: "agent", description: "" } } as never;
const waiting: Partial<StepFocusView> = {
  current: { stepKey: "review", position: 4, state: "waitingForYou", shown: "input" },
  steps: new Map([["review", human]]),
  waitingRequest: request,
};
const working: Partial<StepFocusView> = {
  current: { stepKey: "propose", position: 2, state: "running", shown: "running" },
  steps: new Map([["propose", agent]]),
};
const runner: StepRunner = { state: { status: "idle" }, run: vi.fn(), act: vi.fn() };

function WithDraft(props: { focus: StepFocusView; runner: StepRunner }) {
  return createElement(CurrentStep, {
    ...props,
    earlier: [],
    draft: useRunDraft("thread-1", props.focus.current, REQUEST),
  });
}

let root: Root;
let scrolled: MockInstance<(options?: boolean | ScrollIntoViewOptions) => void>;

async function show(focus: Partial<StepFocusView>, value: ThreadContextValue): Promise<void> {
  const view: StepFocusView = {
    current: null,
    steps: new Map(),
    plans: new Map(),
    waitingRequest: null,
    bindings: null,
    failedAttempt: null,
    failedEnding: null,
    sentBack: null,
    readFailed: null,
    retryRead: vi.fn(),
    ...focus,
  };
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value }, createElement(WithDraft, { focus: view, runner })));
    await Promise.resolve();
  });
  await nextFrame();
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("ResizeObserver", GrowingObserver);
  observers.length = 0;
  paneQuery.current = "";
  scrolled = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => undefined);
  root = createRoot(document.createElement("div"));
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  scrolled.mockRestore();
  vi.unstubAllGlobals();
});

it("holds the top of a step that waits for the viewer while its content loads", async () => {
  await show(waiting, context(answering(null)));
  expect(scrolled).toHaveBeenCalledTimes(1);
  await grow();
  await grow();
  expect(scrolled).toHaveBeenCalledTimes(3);
  expect(scrolled).toHaveBeenLastCalledWith({ block: "start" });
});

it("ends the hold at the viewer's own scroll", async () => {
  await show(waiting, context(answering(null)));
  window.dispatchEvent(new Event("wheel"));
  await grow();
  expect(scrolled).toHaveBeenCalledTimes(1);
});

it("leaves a Run whose agent step works as it was: no scroll, no hold", async () => {
  await show(working, context(answering(null)));
  await grow();
  expect(scrolled).not.toHaveBeenCalled();
  expect(observers).toHaveLength(0);
});

it("brings the step into view once for a viewer it does not wait for, and holds nothing", async () => {
  await show(waiting, context(answering("missing_permission")));
  await grow();
  expect(scrolled).toHaveBeenCalledTimes(1);
  expect(observers).toHaveLength(0);
});

it("ends the hold at the step's first growth after its limit", async () => {
  let time = 0;
  holdStepTop(document.createElement("section"), () => time);
  time = HOLD_STEP_TOP_MS + 1;
  await grow();
  await grow();
  expect(scrolled).toHaveBeenCalledTimes(1);
});

// Spec: the orchestrator, 15 Dec 01:41: a review that hands over to its Run opens the Run at an address naming the step,
// which gets the same hold, for any viewer, as the address is where they asked to go.
it("holds the top of the step an address names while its content loads", async () => {
  paneQuery.current = "step=review";
  await show(waiting, context(answering("missing_permission")));
  expect(scrolled).toHaveBeenCalledTimes(1);
  await grow();
  expect(scrolled).toHaveBeenCalledTimes(2);
});
