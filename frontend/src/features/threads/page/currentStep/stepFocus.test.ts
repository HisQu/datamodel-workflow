import { expect, it } from "vitest";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import { stepFocus, withDraft, type StepFocusFacts } from "./stepFocus";

const facts = (progress: Record<string, StepProgressState>, more: Partial<StepFocusFacts> = {}): StepFocusFacts => ({
  progress,
  runningStep: null,
  awaitsApproval: false,
  waitingStep: null,
  lacksInput: () => false,
  ...more,
});

it("puts the Thread at its first due step, Ready", () => {
  const focus = stepFocus(facts({ extract: "done", review: "due", build: "not_due", publish: "not_due" }));
  expect(focus.current).toEqual({ stepKey: "review", position: 2, state: "ready" });
});

it("says Needs input, never Due, when a due step lacks a required input", () => {
  const focus = stepFocus(facts({ extract: "due" }, { lacksInput: (stepKey) => stepKey === "extract" }));
  expect(focus.current?.state).toBe("needsInput");
});

it("prefers the running step, then the person step waiting, then the first failed step", () => {
  const progress: Record<string, StepProgressState> = { extract: "failed", review: "in_progress", build: "due" };
  expect(stepFocus(facts(progress, { runningStep: "build" })).current).toEqual({ stepKey: "build", position: 3, state: "running" });
  expect(stepFocus(facts(progress, { waitingStep: "review" })).current).toEqual({ stepKey: "review", position: 2, state: "waitingForYou" });
  expect(stepFocus(facts(progress)).current).toEqual({ stepKey: "extract", position: 1, state: "failed" });
});

it("has no current step once every step settled", () => {
  const focus = stepFocus(facts({ extract: "done", review: "skipped" }));
  expect(focus.current).toBeNull();
});

it("lets changed values make a step Ready or Needs input only as module B answers for them, and holds Run while it answers", () => {
  const ready = { stepKey: "count", position: 2, state: "ready" as const };
  expect(withDraft(ready, false, null)).toEqual({ current: ready, pending: false });
  expect(withDraft(ready, true, null)).toEqual({ current: ready, pending: true });
  expect(withDraft(ready, true, 1)).toEqual({ current: { ...ready, state: "needsInput" }, pending: false });
  expect(withDraft({ ...ready, state: "needsInput" }, true, 0)).toEqual({ current: ready, pending: false });
  const failed = { ...ready, state: "failed" as const };
  expect(withDraft(failed, true, 1)).toEqual({ current: failed, pending: false });
});

it("puts a step whose tool waits for its approval at Waiting for approval, neither running nor failed (TR-B1-01)", () => {
  const focus = stepFocus(facts({ expand: "in_progress", annotate: "not_due" }, { runningStep: "expand", awaitsApproval: true }));
  expect(focus.current).toEqual({ stepKey: "expand", position: 1, state: "waitingForApproval" });
});
