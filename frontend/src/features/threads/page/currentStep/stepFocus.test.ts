import { expect, it } from "vitest";
import type { ProjectedStep, StepDisplayState } from "../../../../api/threads/liveMessages";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { stepFocus, logFollowPlace, pendingSendBack, withDraft, type StepFocusFacts } from "./stepFocus";

// Spec: W-22 P7 (D10): module C names the Run's current step and its state; the Run view only chooses what the step offers.
const ORDER = ["extract", "review", "build"];
const at = (step_key: string, display_state: StepDisplayState): ProjectedStep => ({
  step_key,
  progress: "in_progress",
  display_state,
});
const facts = (current: ProjectedStep | null, more: Partial<StepFocusFacts> = {}): StepFocusFacts => ({
  order: ORDER,
  current,
  planLacksInput: () => false,
  ...more,
});

it("puts the Run at the step module C names, with its place in the Workflow", () => {
  expect(stepFocus(facts(at("review", "ready"))).current).toEqual({
    stepKey: "review",
    position: 2,
    state: "ready",
    shown: "ready",
  });
  // has no current step when C names none, as once the Workflow was left or completed.
  expect(stepFocus(facts(null)).current).toBeNull();
});

it("offers the person's answer for C's Input, never Running, while a person step waits (X06)", () => {
  expect(stepFocus(facts(at("review", "input"))).current?.state).toBe("waitingForYou");
});

it("holds a step whose turn waits for a slot or to start as running, named as C names it", () => {
  expect(stepFocus(facts(at("build", "slot"))).current).toEqual({
    stepKey: "build",
    position: 3,
    state: "running",
    shown: "slot",
  });
  expect(stepFocus(facts(at("build", "queued"))).current?.state).toBe("running");
});

it("puts a step whose tool waits for its approval at Waiting for approval, neither running nor failed (TR-B1-01)", () => {
  expect(stepFocus(facts(at("extract", "approval"))).current?.state).toBe("waitingForApproval");
});

it("says Needs input when C says a person gives an input first, or module B's plan names a value that doesn't fit", () => {
  expect(stepFocus(facts(at("extract", "needs_input"))).current?.state).toBe("needsInput");
  expect(
    stepFocus(facts(at("extract", "ready"), { planLacksInput: (stepKey) => stepKey === "extract" })).current?.state,
  ).toBe("needsInput");
});

it("lets changed values make a step Ready or Needs input only as module B answers for them, and holds Run while it answers", () => {
  const ready = { stepKey: "count", position: 2, state: "ready" as const, shown: "ready" as const };
  expect(withDraft(ready, false, null)).toEqual({ current: ready, pending: false });
  expect(withDraft(ready, true, null)).toEqual({ current: ready, pending: true });
  expect(withDraft(ready, true, 1)).toEqual({ current: { ...ready, state: "needsInput" }, pending: false });
  expect(withDraft({ ...ready, state: "needsInput" }, true, 0)).toEqual({ current: ready, pending: false });
  const failed = { ...ready, state: "failed" as const, shown: "failed" as const };
  expect(withDraft(failed, true, 1)).toEqual({ current: failed, pending: false });
  // Review P2-01: Try again waits for the plan of the values changed for it, as Run does.
  expect(withDraft(failed, true, null)).toEqual({ current: failed, pending: true });
});

// Spec: Bärbel's session, 26 Nov (IM-THREAD): a question asked in the chat while a person step waits, and its answer, stay
// in view; the step holds the view again once it asks anew. Fictional entries only.
it("keeps a question the viewer asked after the waiting step asked in view with its answer, until the step asks again", () => {
  const entry = (number: number, author: ThreadEntry["author"], kind: string) =>
    ({ number, author, payload: { kind } }) as unknown as ThreadEntry;
  const ada = { kind: "user", user_id: "ada" } as ThreadEntry["author"];
  const konrad = { kind: "user", user_id: "konrad" } as ThreadEntry["author"];
  const agent = { kind: "agent" } as unknown as ThreadEntry["author"];
  const request = entry(21, agent, "human_step_requested");
  expect(logFollowPlace(request, [request], "ada")).toBe("held");
  expect(logFollowPlace(request, [entry(20, ada, "message"), request], "ada")).toBe("held");
  expect(logFollowPlace(request, [request, entry(22, konrad, "message")], "ada")).toBe("held");
  expect(logFollowPlace(request, [request, entry(22, ada, "message"), entry(24, agent, "message")], "ada")).toBe(
    "newestEntry",
  );
  // The step asks anew: a newer request holds the view again.
  const renewed = entry(26, agent, "human_step_requested");
  expect(logFollowPlace(renewed, [request, entry(22, ada, "message"), renewed], "ada")).toBe("held");
  expect(logFollowPlace(null, [], "ada")).toBe("paneEnd");
});

it("a step sent back says so with the comment while it waits to be run, until a turn of it takes the comment up", () => {
  const entry = (number: number, payload: object) => ({ number, payload }) as unknown as ThreadEntry;
  const draft = { stepKey: "draft", position: 1, state: "ready", shown: "ready" } as const;
  const sendBack = entry(30, {
    kind: "human_input",
    comment: "Cite the charter.",
    review: { decision: "request_changes", send_back_to: "draft" },
  });
  expect(pendingSendBack([entry(29, { kind: "turn_requested", step_key: "draft" }), sendBack], draft)).toEqual({
    entry: 30,
    comment: "Cite the charter.",
  });
  expect(pendingSendBack([sendBack], { ...draft, state: "running", shown: "running" })).toBeNull();
  expect(pendingSendBack([sendBack], { ...draft, stepKey: "check" })).toBeNull();
  expect(pendingSendBack([sendBack, entry(31, { kind: "turn_requested", step_key: "draft" })], draft)).toBeNull();
  expect(
    pendingSendBack([entry(28, { kind: "human_input", comment: null, review: { decision: "approve" } })], draft),
  ).toBeNull();
});
