// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { StepProgressState, ThreadOverview } from "../../../../api/threads/threadDecoders";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import type { StepFocusView } from "../currentStep/useStepFocus";
import WorkflowSteps from "./WorkflowSteps";

// Spec: decisions-frontend.md F100. The current step open, the others one line each; "Run
// to here" and "Run all" ask the server to run the Workflow to a step, and Stop ends that.

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../../shell/workspace", () => ({ useWorkspace: () => ({ open: vi.fn() }), usePaneQuery: () => [new URLSearchParams(), vi.fn()], WorkspaceLink: ({ children }: { children: unknown }) => children }));
vi.mock("../currentStep/CurrentStep", () => ({ default: () => "the-current-step" }));

const runner: StepRunner = { state: { status: "idle" }, run: vi.fn(), act: vi.fn() };
const overview = { workflow: "workflow@1", workflowActive: true, workflowCompleted: false, state: "live", projectId: "fictional-project" } as unknown as ThreadOverview;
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
  return { stepKey, name: stepKey, stepKind: "agent", ready: true, waitsFor: [], reasons: [], inputs: [], asked: [], prompt: null, runsWith: null, runsOn: null };
}

let container: HTMLDivElement;
let root: Root;

async function show(progress: Record<string, StepProgressState>, current: StepFocusView["current"], runTo: string | null = null): Promise<void> {
  const focus: StepFocusView = { current, steps: new Map(), plans: new Map(Object.keys(progress).map((key) => [key, plan(key)])), waitingRequest: null, bindings: null };
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value: context }, createElement(WorkflowSteps, { focus, progress, runTo, runner })));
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
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

it("folds the steps before the current one, and lists the later ones each with Run to here", async () => {
  await show({ annotate: "done", slice: "due", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 2, state: "ready" });
  expect(container.querySelector("details summary")?.textContent).toBe("threads.steps.before");
  expect(container.textContent).toContain("the-current-step");
  expect(button("threads.steps.runToHere")).toHaveLength(2);
  await click(button("threads.steps.runToHere")[0]);
  expect(runner.act).toHaveBeenCalledExactlyOnceWith("run_to", "plan");
  expect(runner.run).not.toHaveBeenCalled();
});

it("runs all steps through the server's run to the last step, and Stop ends that run", async () => {
  await show({ slice: "due", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 1, state: "ready" });
  await click(button("threads.steps.runAll")[0]);
  expect(runner.act).toHaveBeenCalledExactlyOnceWith("run_to", "propose");

  vi.clearAllMocks();
  await show({ slice: "in_progress", plan: "not_due", propose: "not_due" }, { stepKey: "slice", position: 1, state: "running" }, "propose");
  expect(container.textContent).toContain("threads.steps.runningTo");
  expect(button("threads.steps.runAll")).toHaveLength(0);
  await click(button("threads.steps.stop")[0]);
  expect(runner.act).toHaveBeenCalledExactlyOnceWith("run_to", null);
});

it("still offers Run again from an earlier step once no step is current, as when the Workflow is done", async () => {
  await show({ extract: "done" }, null);
  await click(button("threads.current.runAgain")[0]);
  await click(button("threads.current.runAgainFrom")[0]);
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract");
});
