// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { PlannedInput, StepPlan } from "../../../../api/content/stepPlans";
import type { ThreadOverview } from "../../../../api/threads/threadDecoders";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import CurrentStep from "./CurrentStep";
import type { StepFocusView } from "./useStepFocus";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../../shell/workspace", () => ({ useWorkspace: () => ({ open: vi.fn() }), usePaneQuery: () => [new URLSearchParams(), vi.fn()] }));
vi.mock("../../../versions/workflowEdit/WorkflowEditButtons", () => ({ default: () => "update-or-derive" }));
vi.mock("../../../search", () => ({
  LibraryPicker: ({ onPick }: { onPick: (item: { reference: string; name: string }) => void }) =>
    createElement("button", { type: "button", onClick: () => { onPick({ reference: GUIDE, name: "Fictional guide" }); } }, "pick-an-item"),
}));
// Module B answers for the draft (ADR-0032 D7): this test's server takes the picked reference as given.
const draftPlan = vi.fn<(values: Readonly<Record<string, unknown>>) => StepPlan | null>(() => null);
vi.mock("./useDraftStepPlan", () => ({ useDraftStepPlan: (_thread: string, _step: string | null, values: Readonly<Record<string, unknown>>) => draftPlan(values) }));
vi.mock("../../prepare", () => ({ useThreadPreparation: () => ({ prepare: vi.fn() }), useHerePath: () => "/threads/thread-1", editIntent: vi.fn() }));

const ITEM_VERSION = { type: "https://w3id.org/hisqu/dmw/process#ItemVersion", many: false, segmentType: null, holds: [] };
const GUIDE = `0192f0c6-8888-7000-8000-000000000001@${"d".repeat(40)}`;
const runner: StepRunner = { state: { status: "idle" }, run: vi.fn(), act: vi.fn() };
const overview = {
  workflow: "workflow@1",
  workflowActive: true,
  workflowCompleted: false,
  state: "live",
  projectId: "fictional-project",
  bindings: { subject: "letter-1@v1" },
} as unknown as ThreadOverview;
const context = {
  overview,
  viewerIsHost: true,
  mayWrite: true,
  openTurn: null,
  stepName: (stepKey: string | null) => `name of ${stepKey ?? ""}`,
  workflowName: "Fictional Workflow",
} as unknown as ThreadContextValue;

let container: HTMLDivElement;
let root: Root;

async function show(focus: Partial<StepFocusView>): Promise<void> {
  const view: StepFocusView = { current: null, upcoming: [], total: 3, steps: new Map(), plans: new Map(), waitingRequest: null, ...focus };
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value: context }, createElement(CurrentStep, { focus: view, progress: { extract: "failed" }, runner })));
    await Promise.resolve();
  });
}

const labels = () => [...container.querySelectorAll("button")].map((button) => button.textContent);

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  draftPlan.mockImplementation(() => null);
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

it("offers a failed step's recovery in its place, and tries again only when asked", async () => {
  await show({ current: { stepKey: "extract", position: 1, state: "failed" } });
  expect(container.textContent).toContain("threads.current.states.failed");
  expect(labels()).toEqual(expect.arrayContaining(["threads.current.tryAgain", "threads.current.skip", "threads.current.editAndTryAgain", "threads.current.recoveryStep"]));
  expect(runner.run).not.toHaveBeenCalled();
  await act(async () => { [...container.querySelectorAll("button")].find((button) => button.textContent === "threads.current.tryAgain")?.click(); await Promise.resolve(); });
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract", {});
});

it("keeps Run disabled while a step needs input, and never says Due", async () => {
  await show({ current: { stepKey: "extract", position: 1, state: "needsInput" } });
  const run = [...container.querySelectorAll("button")].find((button) => button.textContent === "threads.current.run");
  expect(run?.disabled).toBe(true);
  expect(container.textContent).toContain("threads.current.states.needsInput");
  expect(container.textContent).not.toMatch(/due/i);
});

it("asks Update or Derive in the step's place when the step is to be edited (F33)", async () => {
  await show({ current: { stepKey: "extract", position: 1, state: "ready" }, steps: new Map([["extract", { inWorkflow: "workflow@1", stepKey: "extract", step: null } as never]]) });
  expect(container.textContent).not.toContain("update-or-derive");
  await act(async () => { [...container.querySelectorAll("button")].find((button) => button.textContent === "threads.current.edit")?.click(); await Promise.resolve(); });
  expect(container.textContent).toContain("threads.current.editQuestion");
  expect(container.textContent).toContain("update-or-derive");
});

it("lets a run's chosen item fill a required item input, so Run waits no longer and sends it (F38)", async () => {
  const guide: PlannedInput = { name: "guide", label: "Guide", description: "", accepts: [ITEM_VERSION], required: true, source: "missing", value: null, default: null, wiredFrom: null, takesValue: true, takesItem: true };
  const plan: StepPlan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: false, waitsFor: [], reasons: [{ code: "missing_input", input: "guide", accepts: [ITEM_VERSION] }], inputs: [guide], asked: [], prompt: null };
  draftPlan.mockImplementation((values) => (values["guide"] === GUIDE ? { ...plan, ready: true, reasons: [], inputs: [{ ...guide, source: "run_value", value: GUIDE }] } : null));
  await show({ current: { stepKey: "extract", position: 1, state: "needsInput" }, plans: new Map([["extract", plan]]) });
  const button = (label: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  expect(button("threads.current.run")?.disabled).toBe(true);
  await act(async () => { button("pick-an-item")?.click(); await Promise.resolve(); });
  expect(draftPlan).toHaveBeenLastCalledWith({ guide: GUIDE });
  expect(button("threads.current.run")?.disabled).toBe(false);
  await act(async () => { button("threads.current.run")?.click(); await Promise.resolve(); });
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract", { guide: GUIDE });
});
