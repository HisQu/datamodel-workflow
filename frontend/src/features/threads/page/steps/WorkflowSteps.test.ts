// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ProjectedWorkflow, ThreadViewer } from "../../../../api/threads/liveMessages";
import type { StepProgressState, ThreadOverview } from "../../../../api/threads/threadDecoders";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import { appPaths } from "../../../../shared/routing/appPaths";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import type { StepFocusView } from "../currentStep/useStepFocus";
import WorkflowSteps from "./WorkflowSteps";

// Spec: decisions-frontend.md F100. The current step open, the others one line each; "Run
// to here" and "Run all" ask the server to run the Workflow to a step, and Stop ends that.

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("react-router", () => ({ Link: ({ to, children }: { to: string; children: unknown }) => createElement("a", { href: to }, children as never) }));
// The pane's address, which may name a step (`?step=`), as the Run graph links one.
const paneQuery = vi.hoisted(() => ({ search: "" }));
vi.mock("../../../../shell/workspace", () => ({ useWorkspace: () => ({ open: vi.fn() }), usePaneQuery: () => [new URLSearchParams(paneQuery.search), vi.fn()], WorkspaceLink: ({ children }: { children: unknown }) => children }));
// It shows the earlier steps the step list lets this viewer run again.
vi.mock("../currentStep/CurrentStep", () => ({ default: ({ earlier }: { earlier: readonly string[] }) => `the-current-step ${earlier.join(",")}` }));
vi.mock("./StepReads", () => ({ default: () => null }));
// F126: the switch reads its options from the server; here they are known at once.
vi.mock("../switch/useWorkflowSwitch", () => ({ useSwitchOptions: () => ({ options: { made: [], refused: null, workflows: [] }, error: null }) }));
vi.mock("../switch/WorkflowSwitch", () => ({ default: () => "the-workflow-switch" }));
// The values typed into the current step (PC-3), as the step list's draft holds them.
const typed = vi.hoisted((): { values: Record<string, unknown> } => ({ values: {} }));
vi.mock("../currentStep/useRunDraft", () => ({
  useRunDraft: (_thread: string, current: unknown) => ({ current, values: typed.values, plan: null, pending: false, readFailed: null, retryRead: () => undefined, change: () => undefined }),
}));

// What each opened row asks the prompt parts read with (F148): its step, values and entry.
const promptParts = vi.hoisted(() => ({ calls: [] as unknown[][] }));
vi.mock("../../stepPlans/usePromptParts", () => ({
  usePromptParts: (...args: unknown[]) => {
    promptParts.calls.push(args);
    return null;
  },
}));
// The owner of settings writes the Run's settings (O4).
const threadsApi = vi.hoisted(() => ({ changeSettings: vi.fn(() => Promise.resolve()) }));
vi.mock("../../../../api/threads/threadsApi", async (original) => ({ ...(await original<object>()), ...threadsApi }));
const runner: StepRunner = { state: { status: "idle" }, run: vi.fn(), act: vi.fn() };
const overview = {
  threadId: "thread-1",
  workflow: "workflow@1",
  departures: [],
  state: "live",
  projectId: "fictional-project",
  lastEntryNumber: 9,
  projection: { revision: 9, through_entry: 9, display_status: "ready", workflow: { reference: "workflow@1", active: true, completed: false } },
  detail: { run_skips: {} },
} as unknown as ThreadOverview;
const context = {
  threadId: "thread-1",
  overview,
  viewerIsHost: true,
  mayWrite: true,
  openTurn: null,
  stepName: (stepKey: string | null) => `name of ${stepKey ?? ""}`,
  workflowName: "Fictional Workflow",
} as unknown as ThreadContextValue;

function plan(stepKey: string): ThreadStepPlan {
  return { stepKey, name: stepKey, stepKind: "agent", ready: true, waitsFor: [], reasons: [], inputs: [], asked: [], prompt: null, llmRequirements: null, needsPerson: false, usesLlm: true, runsWith: null };
}

/** Module C allows run, skip and run to for these steps, and stopping a run to a step (W-22 slice 2). */
const openViewer = (stepKeys: readonly string[]): ThreadViewer => ({
  actions: [
    ...stepKeys.flatMap((target) => (["run_step", "skip_step", "run_to"] as const).map((action) => ({ action, target, refusal: null }))),
    { action: "stop_run_to", target: null, refusal: null },
    { action: "switch_workflow", target: null, refusal: null },
  ],
});

let container: HTMLDivElement;
let root: Root;

async function show(progress: Record<string, StepProgressState>, current: StepFocusView["current"], runTo: string | null = null, followed?: ProjectedWorkflow, viewer?: ThreadViewer, of: ThreadOverview = overview): Promise<void> {
  const shown = { ...of, viewer: viewer ?? openViewer(Object.keys(progress)) };
  const value = { ...context, overview: followed === undefined ? shown : { ...shown, projection: { ...overview.projection, workflow: followed } } };
  // Every step starts by itself here.
  const steps = new Map(Object.keys(progress).map((key) => [key, { start: "automatic", step: null } as never]));
  const focus: StepFocusView = { current, steps, plans: new Map(Object.keys(progress).map((key) => [key, plan(key)])), waitingRequest: null, bindings: null, failedAttempt: null, failedEnding: null, sentBack: null, readFailed: null, retryRead: () => undefined };
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value }, createElement(WorkflowSteps, { focus, progress, runTo, runner, listing: null, lastEntryNumber: 9, addressKey: "visit-1" })));
    await Promise.resolve();
  });
}

const button = (label: string) => [...container.querySelectorAll("button")].filter((candidate) => candidate.textContent === label);
const click = async (element: HTMLButtonElement | undefined) => {
  await act(async () => { element?.click(); await Promise.resolve(); });
};

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  typed.values = {};
  paneQuery.search = "";
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

it("folds the steps before the current one, and lists the later ones each with Run to here", async () => {
  await show({ annotate: "done", slice: "due", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 2, state: "ready", shown: "ready" });
  expect(container.querySelector("details summary")?.textContent).toBe("threads.steps.before");
  expect(container.textContent).toContain("the-current-step");
  expect(button("threads.steps.runToHere")).toHaveLength(2);
  await click(button("threads.steps.runToHere")[0]);
  expect(runner.act).toHaveBeenCalledExactlyOnceWith("run_to", "plan", {});
  expect(runner.run).not.toHaveBeenCalled();
});

// Spec: T-10: a person scanning the steps sees that one ran and its checks failed, also while the fold hides its row.
it("names a failed check on the line the earlier steps fold into, and on the step's own row", async () => {
  const mark = "threads.stepStates.checksFailed";
  const steps = [
    { step_key: "draft", display_state: "done" },
    { step_key: "check", display_state: "checks_failed" },
  ];
  const failed = { ...overview, detail: { run_skips: {}, steps } } as unknown as ThreadOverview;
  const review = { stepKey: "review", position: 3, state: "waitingForYou", shown: "input" } as const;
  const progress = { draft: "done", check: "done", review: "in_progress" } as const;
  await show(progress, review, null, undefined, undefined, failed);
  expect(container.querySelector("details summary")?.textContent).toBe(`threads.steps.before ${mark}`);
  const rows = [...container.querySelectorAll("details li > details > summary")];
  expect(rows.map((row) => row.textContent.includes(mark))).toEqual([false, true]);
});

it("opens the step its address names, as a Run graph card links it, also among the folded earlier steps (#192)", async () => {
  paneQuery.search = "step=annotate";
  await show({ annotate: "done", slice: "due", plan: "not_due" }, { stepKey: "slice", position: 2, state: "ready", shown: "ready" });
  const rowOf = (name: string) => [...container.querySelectorAll("li")].find((row) => row.querySelector("summary")?.textContent.includes(name) === true);
  expect(container.querySelector("details")?.open).toBe(true);
  expect(rowOf("name of annotate")?.querySelector("details")?.open).toBe(true);
  expect(rowOf("name of plan")?.querySelector("details")?.open).toBe(false);
});

it("runs all steps through the server's run to the last step, and Stop ends that run", async () => {
  await show({ slice: "due", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 1, state: "ready", shown: "ready" });
  await click(button("threads.steps.runAll")[0]);
  expect(runner.act).toHaveBeenCalledExactlyOnceWith("run_to", "propose", {});

  vi.clearAllMocks();
  await show({ slice: "in_progress", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 1, state: "running", shown: "running" }, "propose");
  expect(container.textContent).toContain("threads.steps.runningTo");
  expect(button("threads.steps.runAll")).toHaveLength(0);
  await click(button("threads.steps.stop")[0]);
  expect(runner.act).toHaveBeenCalledExactlyOnceWith("run_to", null);
});

it("keeps Run all, Run to here, Stop and Switch Workflow in view for a participant who doesn't host, says why, and runs nothing (W-22 slices 2 and 4)", async () => {
  const notHost = (stepKeys: readonly string[]): ThreadViewer => ({
    actions: [
      ...stepKeys.map((target) => ({ action: "run_to" as const, target, refusal: "not_host" as const, concern: "viewer" as const })),
      { action: "stop_run_to", target: null, refusal: "not_host", concern: "viewer" },
      { action: "switch_workflow", target: null, refusal: "not_host", concern: "viewer" },
    ],
  });
  await show({ slice: "due", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 1, state: "ready", shown: "ready" }, null, undefined, notHost(["slice", "plan", "propose"]));
  const offered = [...button("threads.steps.runAll"), ...button("threads.steps.runToHere"), ...button("threads.switch.open")];
  expect(offered).toHaveLength(4);
  expect(offered.map((element) => element.getAttribute("aria-disabled"))).toEqual(["true", "true", "true", "true"]);
  expect(container.textContent).toContain("refusals.not_host");
  await click(offered[0]);
  expect(runner.act).not.toHaveBeenCalled();

  await show({ slice: "in_progress", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 1, state: "running", shown: "running" }, "propose", undefined, notHost(["slice", "plan", "propose"]));
  expect(button("threads.steps.stop")[0]?.getAttribute("aria-disabled")).toBe("true");
});

it("lets the current step run again only earlier steps this viewer may run, each by its own decision (W-22, Sol r3)", async () => {
  // A participant on the host's route: the failed tool step may run, the earlier agent step runs on the host's own route only.
  const viewer: ThreadViewer = {
    actions: [
      { action: "run_step", target: "check", refusal: null },
      { action: "run_step", target: "annotate", refusal: "not_own_route", concern: "viewer" },
      { action: "run_step", target: "slice", refusal: null },
    ],
  };
  await show({ annotate: "done", slice: "done", check: "failed" }, { stepKey: "check", position: 3, state: "failed", shown: "failed" }, null, undefined, viewer);
  expect(container.textContent).toContain("the-current-step slice");
  expect(container.textContent).not.toContain("annotate,");
});

it("still offers Run again from an earlier step once no step is current, as when the Workflow is done", async () => {
  await show({ extract: "done" }, null);
  await click(button("threads.current.runAgain")[0]);
  await click(button("threads.current.runAgainFrom")[0]);
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract");
});

it("sends the values typed into the current step with the run to a step, in the one action (PC-3)", async () => {
  typed.values = { note: "Fictional note" };
  await show({ slice: "due", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 1, state: "ready", shown: "ready" });
  await click(button("threads.steps.runToHere")[1]);
  expect(runner.act).toHaveBeenCalledExactlyOnceWith("run_to", "propose", { note: "Fictional note" });
  expect(runner.run).not.toHaveBeenCalled();
});

it("runs a step a run skipped again, as a done one (PC-4)", async () => {
  await show({ extract: "done", assess: "skipped" }, null);
  await click(button("threads.current.runAgain")[0]);
  await click(button("threads.current.runAgainFrom")[1]);
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("assess");
});

it("runs a step a run skipped from its row, also while a person step waits (Sol S4)", async () => {
  await show({ assess: "skipped", review: "in_progress", merge: "not_due" }, { stepKey: "review", position: 2, state: "waitingForYou", shown: "input" });
  await click(button("threads.current.run")[0]);
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("assess", {});
});

it("runs a skipped step with the values typed in its row (Sol N1)", async () => {
  typed.values = { note: "Fictional note" };
  await show({ assess: "skipped", review: "in_progress" }, { stepKey: "review", position: 2, state: "waitingForYou", shown: "input" });
  await click(button("threads.current.run")[0]);
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("assess", { note: "Fictional note" });
});

it("offers Run on a skipped person step in a saved Thread, which needs no connector (Sol R3)", async () => {
  // X10: a saved Run's host runs a tool step too; the server allows both.
  const saved = { ...context, overview: { ...overview, state: "saved", viewer: openViewer(["extract", "review"]) } } as unknown as ThreadContextValue;
  const steps = new Map([
    ["extract", { start: "automatic", step: { kind: "tool" } } as never],
    ["review", { start: "on_request", step: { kind: "human" } } as never],
  ]);
  const focus: StepFocusView = { current: null, steps, plans: new Map(), waitingRequest: null, bindings: null, failedAttempt: null, failedEnding: null, sentBack: null, readFailed: null, retryRead: () => undefined };
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value: saved }, createElement(WorkflowSteps, { focus, progress: { extract: "done", review: "skipped" }, runTo: null, runner, listing: null, lastEntryNumber: 9, addressKey: "visit-1" })));
    await Promise.resolve();
  });
  await click(button("threads.current.run")[0]);
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("review", {});
});

it("names the Workflow plainly, never by its reference, while its name isn't read yet (visible IDs, 29 Oct)", async () => {
  const unnamed = { ...context, workflowName: null, overview: { ...overview, viewer: openViewer(["extract"]) } } as unknown as ThreadContextValue;
  const focus: StepFocusView = { current: null, steps: new Map(), plans: new Map(), waitingRequest: null, bindings: null, failedAttempt: null, failedEnding: null, sentBack: null, readFailed: null, retryRead: () => undefined };
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value: unnamed }, createElement(WorkflowSteps, { focus, progress: { extract: "done" }, runTo: null, runner, listing: null, lastEntryNumber: 9, addressKey: "visit-1" })));
    await Promise.resolve();
  });
  expect(container.querySelector("header")?.textContent).toContain("threads.workflow.unnamed");
  expect(container.textContent).not.toContain("workflow@1");
});

it("offers the host Switch Workflow…, which opens the switch inside the steps, not a modal (F126, F31)", async () => {
  await show({ write: "done", check: "due" }, { stepKey: "check", position: 2, state: "ready", shown: "ready" });
  expect(container.textContent).not.toContain("the-workflow-switch");
  await click(button("threads.switch.open")[0]);
  expect(container.querySelector("section")?.textContent).toContain("the-workflow-switch");
  expect(button("threads.switch.open")).toHaveLength(0);
});

// Spec: W-22, BW-B-03. Completion and outcome are two things, each opening the entry that shows
// it; a run of a Workflow that promises nothing shows its completion only, never success.
it("shows the completion and the declared outcome apart, each opening its evidence entry", async () => {
  const completed: ProjectedWorkflow = { reference: "workflow@1", active: true, completed: true, completed_entry: 30 };
  const checkFailed: ProjectedWorkflow["outcome"] = {
    state: "unsatisfied",
    conditions: [
      { condition: { kind: "check_passes", step: "check", part: "report" }, state: "unsatisfied", found: "fail", evidence_entry: 21 },
      { condition: { kind: "change_set_merged", step: "review", part: "result" }, state: "satisfied", found: "merge", evidence_entry: 28 },
    ],
  };
  await show({ check: "done", review: "done" }, null, null, { ...completed, outcome: checkFailed });
  const links = [...container.querySelectorAll("header a[href]")].map((link) => [link.textContent, link.getAttribute("href")]);
  expect(links).toContainEqual(["threads.workflow.completed", appPaths.thread("thread-1", 30)]);
  expect(links).toContainEqual(["threads.workflow.outcome.unsatisfied", appPaths.thread("thread-1", 21)]);

  await show({ check: "done", review: "done" }, null, null, { ...completed, outcome: { state: "not_declared" } });
  expect(container.textContent).toContain("threads.workflow.completed");
  expect(container.textContent).not.toContain("threads.workflow.outcome");
});

// Spec: W-22 (Sol S2). A scrapped change set decides the outcome while the later steps are never
// due, so the run is neither completed nor left; an outcome still open on a running run says nothing.
it("shows a decided outcome on a run that goes on, and no open one", async () => {
  const running: ProjectedWorkflow = { reference: "workflow@1", active: true, completed: false };
  const scrapped: ProjectedWorkflow["outcome"] = {
    state: "unsatisfied",
    conditions: [{ condition: { kind: "change_set_merged", step: "review", part: "result" }, state: "unsatisfied", found: "scrap", evidence_entry: 14 }],
  };
  await show({ review: "done", merge: "not_due" }, null, null, { ...running, outcome: scrapped });
  const links = [...container.querySelectorAll("header a[href]")].map((link) => [link.textContent, link.getAttribute("href")]);
  expect(links).toEqual([["threads.workflow.outcome.unsatisfied", appPaths.thread("thread-1", 14)]]);

  await show({ review: "in_progress", merge: "not_due" }, null, null, { ...running, outcome: { state: "undetermined", conditions: [] } });
  expect(container.textContent).not.toContain("threads.workflow.outcome");
});

// Spec: O4 of the workflow design proposal, section 0.8: the Run's
// "Stop before agent steps" is a switch in its steps, which the host flips; it changes that one setting of the Run.
it("lets the host switch Stop before agent steps, changing that one setting of the Run", async () => {
  const settings = { route: null, stop_before_agent_steps: false, permission_profile: "dmw_tools_only" } as unknown as ThreadOverview["settings"];
  const bindings = { content_version: "content@1", corpus_version: null, subject: null } as unknown as ThreadOverview["bindings"];
  const viewer: ThreadViewer = { actions: [...(openViewer(["slice"]).actions ?? []), { action: "change_settings", target: null, refusal: null }] };
  const shown = { ...overview, settings, bindings, viewer };
  const steps = new Map([["slice", { start: "automatic", step: null } as never]]);
  const focus: StepFocusView = { current: { stepKey: "slice", position: 1, state: "ready", shown: "ready" }, steps, plans: new Map([["slice", plan("slice")]]), waitingRequest: null, bindings: null, failedAttempt: null, failedEnding: null, sentBack: null, readFailed: null, retryRead: () => undefined };
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value: { ...context, overview: shown } }, createElement(WorkflowSteps, { focus, progress: { slice: "due" }, runTo: null, runner, listing: null, lastEntryNumber: 9, addressKey: "visit-1" })));
    await Promise.resolve();
  });
  const toggle = container.querySelector<HTMLButtonElement>('[role="switch"]');
  expect(toggle?.getAttribute("aria-label")).toBe("threads.steps.stopBeforeAgentSteps");
  expect(toggle?.getAttribute("aria-checked")).toBe("false");

  await click(toggle ?? undefined);
  expect(threadsApi.changeSettings).toHaveBeenCalledExactlyOnceWith("thread-1", 9, { ...settings, stop_before_agent_steps: true }, bindings);
});

// Spec: F149 (Johannes, 2 Nov: "where do i find that? … I am not seeing any button for that anywhere?"): the Run's graph
// opens from the Run's header, named as the Run's graph; the steps keep no second, small "Graph" button.
it("keeps no graph button of its own: the Run's graph opens from the Run's header", async () => {
  await show({ slice: "due" }, { stepKey: "slice", position: 1, state: "ready", shown: "ready" });
  expect(button("threads.steps.graph")).toHaveLength(0);
  expect(button("threads.runGraph.label")).toHaveLength(0);
});

// Spec: Sol r1 S1 (F148: what is reviewed before the step goes is what it sends): a skipped step's opened row reads its
// prompt parts with the values typed in that row, the ones its Run sends.
it("fills a skipped step's prompt in its row with the values typed there, the ones its Run sends", async () => {
  typed.values = { note: "Fictional note" };
  await show({ assess: "skipped", review: "in_progress" }, { stepKey: "review", position: 2, state: "waitingForYou", shown: "input" });
  const row = [...container.querySelectorAll("li > details")].find((details) => details.textContent.includes("name of assess"));
  await act(async () => {
    if (row instanceof HTMLDetailsElement) {
      row.open = true;
      row.dispatchEvent(new Event("toggle"));
    }
    await Promise.resolve();
  });
  expect(promptParts.calls.at(-1)).toEqual(["thread-1", "assess", { note: "Fictional note" }, 9]);
});
