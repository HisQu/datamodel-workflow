// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { literalType, processTerm } from "../../../../api/content/processTerms";
import { OPEN_DOMAIN, type PlannedInput } from "../../../../api/content/stepPlans";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import type { ThreadOverview } from "../../../../api/threads/threadDecoders";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import CurrentStep from "./CurrentStep";
import type { StepFocusView } from "./useStepFocus";
import { useRunDraft } from "./useRunDraft";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
// The answer form of a waiting person step is its own view; here only where it shows.
vi.mock("./WaitingStepView", () => ({ default: () => "the-waiting-view" }));
vi.mock("../../../../shell/workspace", () => ({ useWorkspace: () => ({ open: vi.fn() }), usePaneQuery: () => [new URLSearchParams(), vi.fn()] }));
// F33's two buttons; "derive-here" chooses Derive, as the real buttons' second one does.
vi.mock("../../../versions/workflowEdit/WorkflowEditButtons", () => ({
  default: ({ onChoose }: { onChoose: (edit: "update" | "derive") => void }) => [
    "update-or-derive",
    createElement("button", { type: "button", key: "derive", onClick: () => { onChoose("derive"); } }, "derive-here"),
  ],
}));
vi.mock("../../../search", () => ({
  LibraryPicker: ({ onPick, buttonLabel }: { onPick: (item: { reference: string; name: string }) => void; buttonLabel: string }) =>
    createElement("button", { type: "button", "data-label": buttonLabel, onClick: () => { onPick({ reference: GUIDE, name: "Fictional guide" }); } }, "pick-an-item"),
}));
// Module B answers for the draft (ADR-0032 D7): this test's server takes the picked reference as given.
const draftPlan = vi.fn<(values: Readonly<Record<string, unknown>>) => ThreadStepPlan | null>(() => null);
const readFailure = vi.hoisted((): { current: unknown } => ({ current: null }));
const retryRead = vi.fn();
vi.mock("./useDraftStepPlan", () => ({ useDraftStepPlan: (_thread: string, _step: string | null, values: Readonly<Record<string, unknown>>) => ({ plan: draftPlan(values), failed: readFailure.current, retry: retryRead }) }));
const prepare = vi.fn();
// The project's decision on a new Thread, which every edit starts (`useNewThread`): allowed unless a test refuses it.
const ALLOWED = { status: "may", decision: { refusal: null, concern: null, remedy: null, projectId: "fictional-project" } };
const writing = vi.hoisted((): { current: unknown } => ({ current: null }));
vi.mock("../../prepare", () => ({
  useThreadPreparation: () => ({ prepare }),
  useNewThread: () => writing.current,
  useHerePath: () => "/threads/thread-1",
  editIntent: (projectId: string, item: unknown, _returnTo: unknown, request: unknown = null) => ({ kind: "edit", projectId, item, ...(request === null ? {} : { request }) }),
  // The start's entry field; picking here makes the entry the Thread's subject.
  DocumentSetField: ({ onChange }: { onChange: (entries: { document: string; label: string }[]) => void }) =>
    createElement("button", { type: "button", onClick: () => { onChange([{ document: "letter-7@v1", label: "Letter 7" }]); } }, "pick-an-entry"),
  entryReference: (entry: { document: string }) => entry.document,
}));
// The item a step input holds, as the card system reads it (F61): its class, version and origin.
vi.mock("../../../workflows/inputCards/itemFacts", () => ({
  useItemFacts: (_project: string | undefined, references: readonly string[]) =>
    new Map(references.filter((reference) => reference === GUIDE).map((reference) => [reference, { kind: "artifact", name: "Fictional guide", reference, version: "1.2.0", origin: { kind: "hand" } }])),
}));
const changeSettings = vi.fn((..._args: unknown[]) => Promise.resolve());
vi.mock("../../../../api/threads/threadsApi", async (original) => ({ ...(await original<object>()), changeSettings: (...args: unknown[]) => changeSettings(...args) }));
// What the step's prompt fills itself, as module C reads it (F148): none unless a test gives some.
const promptParts = vi.hoisted((): { current: unknown } => ({ current: null }));
vi.mock("../../stepPlans/usePromptParts", () => ({ usePromptParts: () => promptParts.current }));

const ITEM_VERSION = { type: processTerm("ItemVersion"), many: false, segmentType: null, holds: [] };
const DOCUMENT = { type: processTerm("Document"), many: false, segmentType: null, holds: [] };
const TEXT = { type: literalType("string"), many: false, segmentType: null, holds: [] };
const GUIDE = `0192f0c6-8888-7000-8000-000000000001@${"d".repeat(40)}`;
const runner: StepRunner = { state: { status: "idle" }, run: vi.fn(), act: vi.fn() };
const overview = {
  threadId: "thread-1",
  workflow: "workflow@1",
  workflowActive: true,
  workflowCompleted: false,
  state: "live",
  host: "owner",
  needs: { connector: true, llm: true },
  projectId: "fictional-project",
  bindings: { subject: "letter-1@v1", corpus_version: `corpus-1@${"c".repeat(40)}` },
  settings: { route: null },
  lastEntryNumber: 12,
  viewer: {
    actions: [
      { action: "run_step", target: "extract", refusal: null },
      { action: "skip_step", target: "extract", refusal: null },
      { action: "change_settings", target: null, refusal: null },
    ],
  },
} as unknown as ThreadOverview;
const context = {
  threadId: "thread-1",
  overview,
  viewerIsHost: true,
  mayWrite: true,
  openTurn: null,
  stepName: (stepKey: string | null) => `name of ${stepKey ?? ""}`,
  workflowName: "Fictional Workflow",
  currentStep: { current: null },
  highlightedEntry: null,
} as unknown as ThreadContextValue;

/** The step list holds the draft (PC-3); here, as there, through `useRunDraft`. */
function WithDraft(props: { focus: StepFocusView; runner: StepRunner }) {
  return createElement(CurrentStep, { ...props, earlier: [], draft: useRunDraft("thread-1", props.focus.current, 12) });
}

let container: HTMLDivElement;
let root: Root;

async function show(focus: Partial<StepFocusView>, value: ThreadContextValue = context): Promise<void> {
  const view: StepFocusView = { current: null, steps: new Map(), plans: new Map(), waitingRequest: null, bindings: null, failedAttempt: null, failedEnding: null, readFailed: null, retryRead: vi.fn(), ...focus };
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value }, createElement(WithDraft, { focus: view, runner })));
    await Promise.resolve();
  });
}

const labels = () => [...container.querySelectorAll("button")].map((button) => button.textContent);
const button = (label: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
const click = async (label: string) => {
  await act(async () => { button(label)?.click(); await Promise.resolve(); });
};

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  draftPlan.mockImplementation(() => null);
  promptParts.current = null;
  readFailure.current = null;
  writing.current = ALLOWED;
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

// Spec: F133 (Johannes, 25 Nov 14:16): a step that failed for want of its result, or was stopped, says that beside
// Try again, never "its problem is in the log" when its attempt recorded none.
it("says why its latest attempt failed when it recorded no problem", async () => {
  const failed = { stepKey: "extract", position: 1, state: "failed", shown: "failed" } as const;
  await show({ current: failed, failedEnding: { kind: "noOutput", incomplete: "max_tokens" } });
  expect(container.textContent).toContain("threads.current.noOutputStopped");
  expect(container.textContent).not.toContain("threads.current.failed");
  expect(labels()).toContain("threads.current.tryAgain");
  await show({ current: failed, failedEnding: { kind: "stopped" } });
  expect(container.textContent).toContain("threads.current.stopped");
  await show({ current: failed, failedEnding: null });
  expect(container.textContent).toContain("threads.current.failed");
});

it("offers a failed step's recovery under Change step, and tries again only when asked", async () => {
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" } });
  expect(container.textContent).toContain("threads.stepStates.failed");
  expect(labels()).toEqual(["threads.current.tryAgain", "threads.current.change"]);
  await click("threads.current.change");
  expect(labels()).toEqual(expect.arrayContaining(["threads.current.skip", "threads.current.editAndTryAgain", "threads.current.recoveryStep", "threads.current.newStep"]));
  expect(runner.run).not.toHaveBeenCalled();
  await click("threads.current.tryAgain");
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract", {});
});

it("keeps Skip under Change step for a participant who doesn't host, saying why, without the host's edit and swap (W-22 slice 2)", async () => {
  const viewer = { actions: [{ action: "run_step", target: "extract", refusal: null }, { action: "skip_step", target: "extract", refusal: "not_host", concern: "viewer" }] };
  const participant = { ...context, viewerIsHost: false, overview: { ...overview, viewer } } as unknown as ThreadContextValue;
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" } }, participant);
  await click("threads.current.change");
  const skip = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent.startsWith("threads.current.skip"));
  expect(skip?.textContent).toBe("threads.current.skiprefusals.not_host");
  expect(skip?.getAttribute("aria-disabled")).toBe("true");
  expect(labels()).not.toContain("threads.current.editAndTryAgain");
  expect(labels()).not.toContain("threads.current.recoveryStep");
  expect(labels()).not.toContain("threads.current.newStep");
  skip?.click();
  expect(runner.act).not.toHaveBeenCalled();
});

// Spec: P-B (intent-map.md:41), W-22 slice 4 taste round 3 (R3-1): an unavailable action says where it can be done.
it("tells a participant of a saved Run that taking the Run over lets them run its step", async () => {
  const viewer = { actions: [{ action: "run_step", target: "extract", refusal: "saved_not_host", concern: "viewer" }] };
  const saved = { ...context, viewerIsHost: false, mayWrite: false, overview: { ...overview, state: "saved", viewer } } as unknown as ThreadContextValue;
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" } }, saved);
  const tryAgain = button("threads.current.tryAgain");
  expect(tryAgain?.getAttribute("aria-disabled")).toBe("true");
  const reason = container.querySelector(`[id="${tryAgain?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toBe("threads.current.runSavedNotHost");
});

// Spec: package run-needs-honest, Sol r1 finding 3: a Run that needs no DMW Connector (module C's `needs`) is run by
// its owner on no PC, so its refusal names the owner and asks for no PC.
it("tells a participant of a Run that needs no PC that only its owner runs its steps", async () => {
  const viewer = { actions: [{ action: "run_step", target: "extract", refusal: "saved_not_host", concern: "viewer" }] };
  const noPc = { ...overview, state: "saved", viewer, needs: { connector: false, llm: false } };
  const reader = { ...context, viewerIsHost: false, mayWrite: false, nameOf: (id: string) => id, overview: noPc } as unknown as ThreadContextValue;
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" } }, reader);
  const tryAgain = button("threads.current.tryAgain");
  const reason = container.querySelector(`[id="${tryAgain?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toBe("threads.current.runNotHost");
});

it("tells a participant of a Run that needs no PC, who may ask for its host role, how to take it over", async () => {
  // Spec: the orchestrator, 17 Nov 23:15: the step's take-over showed only on a Run that needs a DMW Connector.
  const viewer = { actions: [{ action: "run_step", target: "extract", refusal: "saved_not_host", concern: "viewer" }, { action: "request_hosting", target: null, refusal: null }] };
  const noPc = { ...overview, state: "saved", viewer, needs: { connector: false, llm: false } };
  const participant = { ...context, viewerIsHost: false, mayWrite: false, nameOf: (id: string) => id, overview: noPc } as unknown as ThreadContextValue;
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" } }, participant);
  const tryAgain = button("threads.current.tryAgain");
  const reason = container.querySelector(`[id="${tryAgain?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toBe("threads.current.runTakeOver");
});

it("offers a closed Run's host no Try again: refused by where the Run is, not offered (W-22 slice 4, Sol r1 S2)", async () => {
  const viewer = { actions: [{ action: "run_step", target: "extract", refusal: "closed", concern: "state" }] };
  const closed = { ...context, overview: { ...overview, state: "closed", viewer } } as unknown as ThreadContextValue;
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" } }, closed);
  expect(labels()).not.toContain("threads.current.tryAgain");
});

// Spec: W-22 P7, audit C2-01: the current step names module C's state, so a turn waiting to start or for a slot never reads Running.
it.each([
  ["queued", "threads.stepStates.queued"],
  ["slot", "threads.stepStates.waiting"],
] as const)("names a step whose turn C shows %s with C's word, offering nothing to run", async (shown, word) => {
  await show({ current: { stepKey: "extract", position: 1, state: "running", shown } });
  expect(container.textContent).toContain(word);
  expect(container.textContent).not.toContain("threads.stepStates.running");
  expect(labels()).toEqual([]);
});

// Spec: the #230/#231 review of 25 Nov, P2-01: Try again sends what Run would, so a value the plan refuses, such as
// a fraction typed for a whole number, keeps it from sending, as it keeps Run and Start.
it("offers no Try again while the plan refuses the step's values", async () => {
  const count: PlannedInput = { name: "count", label: "Count", description: "", accepts: [TEXT], required: false, source: "run_value", value: null, default: 5, wiredFrom: null, made: null, takesValue: true, takesItem: false, lineages: [], itemKinds: [], asksPerson: false, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "tool", ready: false, waitsFor: [], reasons: [{ code: "invalid_value", input: "count", accepts: [TEXT] }], inputs: [count], asked: [], prompt: null, llmRequirements: null, needsPerson: false, usesLlm: false, runsWith: null };
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" }, plans: new Map([["extract", plan]]) });
  expect(button("threads.current.tryAgain")?.disabled).toBe(true);
  await click("threads.current.tryAgain");
  expect(runner.run).not.toHaveBeenCalled();
});

// Spec: the #230/#231 review of 25 Nov, P2-03: an agent step waiting for what a person gives shows its prompt with
// the question, never inside the fold.
it("shows the prompt of an agent step that needs input beside its question, outside the fold", async () => {
  const notes: PlannedInput = { name: "notes", label: "Notes", description: "", accepts: [TEXT], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: false, lineages: [], itemKinds: [], asksPerson: true, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: false, waitsFor: [], reasons: [{ code: "missing_input", input: "notes", accepts: [TEXT] }], inputs: [notes], asked: [], prompt: "Summarise {notes}.", llmRequirements: null, needsPerson: true, usesLlm: true, runsWith: null };
  await show({ current: { stepKey: "extract", position: 1, state: "needsInput", shown: "ready" }, plans: new Map([["extract", plan]]) });
  const asked = container.querySelector("section > ul");
  expect(asked?.textContent).toContain("Summarise {notes}.");
  expect(asked?.querySelector('textarea[aria-label="Notes"]')).not.toBeNull();
  expect(container.querySelector(":scope section > details")?.textContent ?? "").not.toContain("Summarise {notes}.");
});

// Spec: the review of 25 Nov, R2-06: once the answer fits, the step is ready, and its prompt stays where the person
// read it while they press Run, not folded away.
it("keeps the prompt beside the question once the answer makes the step ready", async () => {
  const guide: PlannedInput = { name: "guide", label: "Guide", description: "", accepts: [ITEM_VERSION], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: true, lineages: [], itemKinds: [], asksPerson: true, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: false, waitsFor: [], reasons: [{ code: "missing_input", input: "guide", accepts: [ITEM_VERSION] }], inputs: [guide], asked: [], prompt: "Follow {guide}.", llmRequirements: null, needsPerson: true, usesLlm: true, runsWith: null };
  draftPlan.mockImplementation((values) => (values["guide"] === GUIDE ? { ...plan, ready: true, reasons: [], inputs: [{ ...guide, source: "run_value", value: GUIDE }] } : null));
  await show({ current: { stepKey: "extract", position: 1, state: "needsInput", shown: "needs_input" }, plans: new Map([["extract", plan]]) });
  await act(async () => { button("pick-an-item")?.click(); await Promise.resolve(); });
  expect(button("threads.current.run")?.disabled).toBe(false);
  expect(container.querySelector("section > ul")?.textContent).toContain("Follow {guide}.");
});

// Spec: usability audit A3-1 (run-recovery brief, 26 Nov): a later person step asks for a required input nothing filled.
it("lets a person enter a later person step's missing input and run it with that value", async () => {
  const guide: PlannedInput = { name: "guide", label: "Guide", description: "", accepts: [ITEM_VERSION], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: true, lineages: [], itemKinds: [], asksPerson: true, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "review", name: "Review", stepKind: "human", ready: false, waitsFor: [], reasons: [{ code: "missing_input", input: "guide", accepts: [ITEM_VERSION] }], inputs: [guide], asked: [], prompt: null, llmRequirements: null, needsPerson: true, usesLlm: false, runsWith: null };
  draftPlan.mockImplementation((values) => (values["guide"] === GUIDE ? { ...plan, ready: true, reasons: [], inputs: [{ ...guide, source: "run_value", value: GUIDE }] } : null));
  const atReview = { ...context, overview: { ...overview, viewer: { actions: [{ action: "run_step", target: "review", refusal: null }] } } } as unknown as ThreadContextValue;
  await show({ current: { stepKey: "review", position: 3, state: "needsInput", shown: "needs_input" }, plans: new Map([["review", plan]]) }, atReview);
  expect(button("threads.current.run")?.disabled).toBe(true);
  await click("pick-an-item");
  expect(button("threads.current.run")?.disabled).toBe(false);
  await click("threads.current.run");
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("review", { guide: GUIDE });
});

// Spec: review R2-01 of 25 Nov and usability audit A3-11 (run-recovery brief, 26 Nov): a plan for changed values, or the
// step's own plan or request, that couldn't be read says so and reads again on request, never waiting with no way on.
it.each([
  ["the plan for changed values", "threads.current.planReadFailed", "failed"],
  ["the step's plan or request", "threads.current.stepReadFailed", "waitingForYou"],
] as const)("says %s couldn't be read and reads it again when asked", async (_what, title, state) => {
  const retryStep = vi.fn();
  const step = state === "waitingForYou" ? { readFailed: { kind: "serverUnreachable" } as never, retryRead: retryStep } : {};
  if (state === "failed") readFailure.current = { kind: "serverUnreachable" };
  await show({ current: { stepKey: "extract", position: 1, state, shown: state === "failed" ? "failed" : "input" }, ...step });
  const notice = container.querySelector("[role='alert']");
  expect(notice?.textContent).toContain(title);
  await act(async () => { [...(notice?.querySelectorAll("button") ?? [])].find((again) => again !== button("threads.current.tryAgain"))?.click(); await Promise.resolve(); });
  expect(state === "failed" ? retryRead : retryStep).toHaveBeenCalledOnce();
});

it("asks for a missing input instead of naming a state, so nothing competes with the Thread's Input (F54, F56)", async () => {
  const notes: PlannedInput = { name: "notes", label: "Interview notes", description: "", accepts: [TEXT], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: false, lineages: [], itemKinds: [], asksPerson: true, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: false, waitsFor: [], reasons: [{ code: "missing_input", input: "notes", accepts: [TEXT] }], inputs: [notes], asked: [], prompt: null, llmRequirements: null, needsPerson: true, usesLlm: true, runsWith: null };
  await show({ current: { stepKey: "extract", position: 1, state: "needsInput", shown: "needs_input" }, plans: new Map([["extract", plan]]) });
  expect(button("threads.current.run")?.disabled).toBe(true);
  // Notes are text: written in a text area that grows with them.
  expect(container.querySelector('textarea[aria-label="Interview notes"]')).not.toBeNull();
  expect(container.textContent).not.toContain("threads.stepStates.");
  // The question is the reason: it is not said twice.
  expect(container.textContent).not.toContain("threads.plan.reasons");
  expect(container.textContent).not.toMatch(/due/i);
});

it("folds what the plan fills under Filled automatically, the prompt first (F56)", async () => {
  const outline: PlannedInput = { name: "outline", label: "Outline", description: "", accepts: [TEXT], required: true, source: "workflow_default", value: "Three points.", default: "Three points.", wiredFrom: null, made: null, takesValue: true, takesItem: false, lineages: [], itemKinds: [], asksPerson: false, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: true, waitsFor: [], reasons: [], inputs: [outline], asked: [], prompt: "Summarise {outline}.", llmRequirements: null, needsPerson: false, usesLlm: true, runsWith: null };
  await show({ current: { stepKey: "extract", position: 1, state: "ready", shown: "ready" }, plans: new Map([["extract", plan]]) });
  const fold = container.querySelector("details");
  expect(fold?.querySelector("summary")?.textContent).toBe("threads.current.filled");
  expect(fold?.textContent).toContain("Summarise {outline}.");
  expect(fold?.querySelector<HTMLTextAreaElement>('textarea[aria-label="Outline"]')?.value).toBe("Three points.");
  expect(button("threads.current.run")?.disabled).toBe(false);
});

// Spec: #231 (the orchestrator's brief of 25 Nov): stopped before an agent step, its prompt and what is asked come
// first; the context it was given (the entry, the examples, the guideline) stays folded, on demand, each once.
it("shows a stopped agent step's prompt first and leaves the context it was given folded", async () => {
  const outline: PlannedInput = { name: "outline", label: "Outline", description: "", accepts: [TEXT], required: true, source: "workflow_default", value: "Three points.", default: "Three points.", wiredFrom: null, made: null, takesValue: true, takesItem: false, lineages: [], itemKinds: [], asksPerson: false, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: true, waitsFor: [], reasons: [], inputs: [outline], asked: [], prompt: "Summarise {outline} with {labels}.", llmRequirements: null, needsPerson: false, usesLlm: true, runsWith: null };
  promptParts.current = {
    prompt: "Summarise Three points. with the invented labels.",
    parts: [{ name: "labels", source: "selector", selectorKind: "label_list", input: null, text: "the invented labels", referencesRead: [], referencesShown: [], problem: null }],
  };
  const stopping = { ...context, overview: { ...overview, settings: { route: null, stop_before_agent_steps: true } } } as unknown as ThreadContextValue;
  await show({ current: { stepKey: "extract", position: 1, state: "ready", shown: "ready" }, plans: new Map([["extract", plan]]) }, stopping);

  const fold = container.querySelector<HTMLDetailsElement>(":scope section > details");
  expect(fold?.open).toBe(false);
  expect(fold?.textContent).not.toContain("Summarise Three points.");
  expect(fold?.textContent).toContain("workflows.node.selectors.label_list");
  // The prompt first, as written: as it will be sent, it repeats the context, so it opens on request (Sol r1 S1).
  const firstCard = container.querySelector("section > ul");
  expect(firstCard?.querySelector("p")?.textContent).toBe("Summarise {outline} with {labels}.");
  const sent = firstCard?.querySelector("details");
  expect(sent?.open).toBe(false);
  expect(sent?.textContent).toContain("Summarise Three points. with the invented labels.");
});

it("asks Which entry? when the Thread works on none, and makes the picked one its subject (F56)", async () => {
  const units: PlannedInput = { name: "units", label: "Units", description: "", accepts: [DOCUMENT], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: false, takesItem: false, lineages: [], itemKinds: [], asksPerson: false, asksEntry: true, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "tool", ready: false, waitsFor: [], reasons: [{ code: "missing_context", input: "units", accepts: [DOCUMENT] }], inputs: [units], asked: [], prompt: null, llmRequirements: null, needsPerson: false, usesLlm: false, runsWith: null };
  await show({ current: { stepKey: "extract", position: 1, state: "needsInput", shown: "needs_input" }, plans: new Map([["extract", plan]]) });
  expect(container.textContent).toContain("threads.current.entry.question");
  expect(container.textContent).not.toContain("threads.plan.reasons");
  await click("pick-an-entry");
  expect(changeSettings).toHaveBeenCalledExactlyOnceWith("thread-1", 12, overview.settings, { ...overview.bindings, subject: "letter-7@v1" });
});

it("asks Update or Derive when the step is to be edited, and swapping opens a Thread, never the editor (F33, F56)", async () => {
  await show({ current: { stepKey: "extract", position: 1, state: "ready", shown: "ready" }, steps: new Map([["extract", { inWorkflow: "workflow@1", inWorkflowName: "Fictional Workflow", stepKey: "extract", step: null, reads: [] } as never]]) });
  expect(container.textContent).not.toContain("update-or-derive");
  await click("threads.current.change");
  await click("threads.current.edit");
  expect(container.textContent).toContain("threads.current.editQuestion");
  expect(container.textContent).toContain("update-or-derive");
  await click("threads.current.change");
  await click("threads.current.swap");
  expect(prepare).toHaveBeenCalledExactlyOnceWith({ kind: "edit", projectId: "fictional-project", item: { itemKind: "workflow", name: "Fictional Workflow", reference: "workflow@1" } });
});

it("derives the step's Workflow as this Run's Workflow runs it, so its save copies each library Workflow on the way (F33, ADR-0037 D7)", async () => {
  await show({ current: { stepKey: "extract", position: 1, state: "ready", shown: "ready" }, steps: new Map([["extract", { inWorkflow: "inner@2", inWorkflowName: "Fictional inner Workflow", stepKey: "extract", step: null, reads: [] } as never]]) });
  await click("threads.current.change");
  await click("threads.current.edit");
  await click("derive-here");
  expect(prepare).toHaveBeenCalledExactlyOnceWith({
    kind: "edit",
    projectId: "fictional-project",
    item: { itemKind: "workflow", name: "Fictional inner Workflow", reference: "inner@2" },
    request: { within: "workflow@1" },
  });
});

it("lets a run's chosen item fill a required item input, so Run waits no longer and sends it (F38)", async () => {
  const guide: PlannedInput = { name: "guide", label: "Guide", description: "", accepts: [ITEM_VERSION], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: true, lineages: [], itemKinds: [], asksPerson: true, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: false, waitsFor: [], reasons: [{ code: "missing_input", input: "guide", accepts: [ITEM_VERSION] }], inputs: [guide], asked: [], prompt: null, llmRequirements: null, needsPerson: true, usesLlm: true, runsWith: null };
  draftPlan.mockImplementation((values) => (values["guide"] === GUIDE ? { ...plan, ready: true, reasons: [], inputs: [{ ...guide, source: "run_value", value: GUIDE }] } : null));
  await show({ current: { stepKey: "extract", position: 1, state: "needsInput", shown: "needs_input" }, plans: new Map([["extract", plan]]) });
  expect(button("threads.current.run")?.disabled).toBe(true);
  await act(async () => { button("pick-an-item")?.click(); await Promise.resolve(); });
  expect(draftPlan).toHaveBeenLastCalledWith({ guide: GUIDE });
  expect(button("threads.current.run")?.disabled).toBe(false);
  await act(async () => { button("threads.current.run")?.click(); await Promise.resolve(); });
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract", { guide: GUIDE });
});

// Spec: P-B (intent-map.md:41) and IM-PROJECTS 24 Nov: a host who may no longer propose changes sees Edit, Swap and
// New step unavailable with the permission they need, and an input card offers no Edit that would be refused.
it("says why the host's edits are unavailable once the project refuses them a new Thread (GS-8)", async () => {
  writing.current = {
    status: "notPermitted",
    // No project named and no Ask here: the Access page link and Ask are BlockedState's own, tested with it.
    decision: { refusal: "missing_permission", concern: "viewer", remedy: { needs: "propose", holders: [], deciders: [], canRequest: false }, projectId: null },
  };
  const guide: PlannedInput = { name: "guide", label: "Guide", description: "", accepts: [ITEM_VERSION], required: true, source: "workflow_default", value: GUIDE, default: GUIDE, wiredFrom: null, made: null, takesValue: true, takesItem: true, lineages: [], itemKinds: [], asksPerson: false, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: true, waitsFor: [], reasons: [], inputs: [guide], asked: [], prompt: null, llmRequirements: null, needsPerson: false, usesLlm: true, runsWith: null };
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" }, plans: new Map([["extract", plan]]) });
  expect(labels()).not.toContain("workflows.inputCard.edit");
  await click("threads.current.change");
  const edit = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent.startsWith("threads.current.editAndTryAgain"));
  expect(edit?.getAttribute("aria-disabled")).toBe("true");
  expect(edit?.textContent).toContain("refusals.blocked.need");
  // Who can give it, once beside the menu (Sol r2 S1 of E2).
  expect(container.textContent).toContain("refusals.blocked.administrator");
  edit?.click();
  expect(prepare).not.toHaveBeenCalled();
});

it("shows a prefilled item by its class, version and origin, with Edit opening its Thread (F61)", async () => {
  const guide: PlannedInput = { name: "guide", label: "Guide", description: "", accepts: [ITEM_VERSION], required: true, source: "workflow_default", value: GUIDE, default: GUIDE, wiredFrom: null, made: null, takesValue: true, takesItem: true, lineages: [], itemKinds: [], asksPerson: false, asksEntry: false, domain: OPEN_DOMAIN };
  const plan: ThreadStepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: true, waitsFor: [], reasons: [], inputs: [guide], asked: [], prompt: null, llmRequirements: null, needsPerson: false, usesLlm: true, runsWith: null };
  await show({ current: { stepKey: "extract", position: 1, state: "ready", shown: "ready" }, plans: new Map([["extract", plan]]) });
  const card = container.querySelector("details li");
  // Its class in the process vocabulary, not the port's generic "Item".
  expect(card?.textContent).toContain("reviews.kinds.artifact");
  expect(card?.textContent).not.toContain("ItemVersion");
  expect(card?.textContent).toContain("workflows.inputCard.version");
  expect(card?.textContent).toContain("workflows.node.madeByHand");
  // The picker names the item it holds, not "Choose".
  expect(button("pick-an-item")?.dataset["label"]).toBe("Fictional guide");
  await click("workflows.inputCard.edit");
  expect(prepare).toHaveBeenCalledExactlyOnceWith({ kind: "edit", projectId: "fictional-project", item: { itemKind: "artifact", name: "Fictional guide", reference: GUIDE } });
});

// Spec: P1 of the F143 lead's run-frame proposal (IM-THREAD: each fact said once): a waiting person step shows what its
// request asks, the instructions its log entry leaves to it, in place of the step's general description.
it("shows a waiting person step's instructions in place of its description", async () => {
  const instructions = "Review the fictional change set.";
  const request = { number: 7, payload: { kind: "human_step_requested", step: "review@1", step_key: "review", instructions, inputs: [], translations: null, response: { kind: "text" } } } as unknown as StepFocusView["waitingRequest"];
  const review = { start: "automatic", number: "1", reads: [], step: { kind: "human", description: "The person reviews what the step before proposed." } } as never;
  await show({ current: { stepKey: "review", position: 1, state: "waitingForYou", shown: "input" }, steps: new Map([["review", review]]), waitingRequest: request });

  expect(container.textContent).toContain(instructions);
  expect(container.querySelector("details")).toBeNull();
  expect(container.textContent).not.toContain("The person reviews what the step before proposed.");
  expect(container.textContent).toContain("the-waiting-view");
});

// Spec: P2 / Johannes, 5 Nov 17:01: generic review-change-set instructions fold, without losing their text.
it("folds a Run review's instructions and reveals them on request", async () => {
  const instructions = "Review the fictional change set.";
  const request = { number: 7, payload: { kind: "human_step_requested", step: "review@1", step_key: "review", instructions, inputs: [], translations: null, response: { kind: "review_change_set", input: "change_set" } } } as unknown as StepFocusView["waitingRequest"];
  await show({ current: { stepKey: "review", position: 1, state: "waitingForYou", shown: "input" }, waitingRequest: request });
  const fold = container.querySelector("details");
  expect(fold).not.toBeNull();
  expect(fold?.open).toBe(false);
  expect(fold?.textContent).toContain(instructions);
  expect(container.textContent).toContain("the-waiting-view");
  await act(async () => { fold?.querySelector("summary")?.click(); await Promise.resolve(); });
  expect(fold?.open).toBe(true);
});

it("opens a step that waits for you at its top, once for each request, not at the log's end above it", async () => {
  // Spec: usability round 1 (4 Nov), P1 on Demo 2's accept step: the first screen showed the log's tail and one line
  // of the regest; Johannes, 06:51: "the viewport of everything for clarity and focus".
  // The step's own section element is what comes into view.
  const scrolled = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => undefined);
  const nextFrame = () => act(async () => { await new Promise((resolve) => { requestAnimationFrame(() => { resolve(undefined); }); }); });
  const value = { ...context, currentStep: { current: null } } as unknown as ThreadContextValue;
  const request = (number: number) => ({ number, payload: { kind: "human_step_requested", step: "accept@1", step_key: "accept", instructions: "", inputs: [], translations: null, response: { kind: "text" } } }) as unknown as StepFocusView["waitingRequest"];
  const accept = { start: "automatic", number: "4", reads: [], step: { kind: "human", description: "" } } as never;
  const waiting = (number: number) => ({ current: { stepKey: "accept", position: 4, state: "waitingForYou" as const, shown: "input" as const }, steps: new Map([["accept", accept]]), waitingRequest: request(number) });
  await show(waiting(63), value);
  await nextFrame();
  await show(waiting(63), value);
  await nextFrame();
  expect(scrolled).toHaveBeenCalledTimes(1);
  expect(scrolled).toHaveBeenCalledWith({ block: "start" });
  await show(waiting(70), value);
  await nextFrame();
  expect(scrolled).toHaveBeenCalledTimes(2);
  scrolled.mockRestore();
});

it("brings a failed step into view at its top, once for each failure, so its problem is not above the view (#209 4.2)", async () => {
  // Spec: #209 4.2, "On error, bring the explanatory message into view"; the problem is said on the step (#209 2.3).
  const scrolled = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => undefined);
  const nextFrame = () => act(async () => { await new Promise((resolve) => { requestAnimationFrame(() => { resolve(undefined); }); }); });
  const value = { ...context, currentStep: { current: null } } as unknown as ThreadContextValue;
  const failed = (attempt: number) => ({ current: { stepKey: "extract", position: 1, state: "failed" as const, shown: "failed" as const }, failedAttempt: attempt });
  await show(failed(9), value);
  await nextFrame();
  await show(failed(9), value);
  await nextFrame();
  expect(scrolled).toHaveBeenCalledTimes(1);
  expect(scrolled).toHaveBeenCalledWith({ block: "start" });
  await show(failed(14), value);
  await nextFrame();
  expect(scrolled).toHaveBeenCalledTimes(2);
  scrolled.mockRestore();
});

// Spec: Sol review 2, R4 (4 Nov): a result's "Open Run" link names its entry (#12); the Run opens there. Bärbel's session,
// 26 Nov (IM-THREAD): once the viewer asked since the step asked, the answer is found when the Run opens again (F5).
it.each([["an address that names an entry", { highlightedEntry: 12 }], ["the log's newest entry, once the viewer asked since the step asked", { logFollow: "newestEntry" }]])("leaves the view to %s, when a step waits for you", async (_, leads) => {
  const scrolled = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => undefined);
  const value = { ...context, currentStep: { current: null }, ...leads } as unknown as ThreadContextValue;
  const request = { number: 63, payload: { kind: "human_step_requested", step: "accept@1", step_key: "accept", instructions: "", inputs: [], translations: null, response: { kind: "text" } } } as unknown as StepFocusView["waitingRequest"];
  const accept = { start: "automatic", number: "4", reads: [], step: { kind: "human", description: "" } } as never;
  await show({ current: { stepKey: "accept", position: 4, state: "waitingForYou", shown: "input" }, steps: new Map([["accept", accept]]), waitingRequest: request }, value);
  await act(async () => { await new Promise((resolve) => { requestAnimationFrame(() => { resolve(undefined); }); }); });
  expect(scrolled).not.toHaveBeenCalled();
  scrolled.mockRestore();
});

it("never invites to take over a Run that needs no PC a participant module C refuses its host role", async () => {
  // Spec: the orchestrator's package after 2912ee4e0: a person is never invited to something they cannot do; Konrad, who
  // may not release, was told to take over the release Run.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  const viewer = { actions: [{ action: "run_step", target: "extract", refusal: "saved_not_host", concern: "viewer" }, { action: "request_hosting", target: null, refusal: "missing_permission", concern: "viewer", remedy, permission_source: "process_schema" }] };
  const noPc = { ...overview, state: "saved", viewer, needs: { connector: false, llm: false } };
  const participant = { ...context, viewerIsHost: false, mayWrite: false, nameOf: (id: string) => id, overview: noPc } as unknown as ThreadContextValue;
  await show({ current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" } }, participant);
  const tryAgain = button("threads.current.tryAgain");
  const reason = container.querySelector(`[id="${tryAgain?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toBe("threads.current.runNotHost");
});
