import { expect, it } from "vitest";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { composerCollapse, type ComposerAct } from "./reviewComposer";

// Spec: Daniel, via Johannes, 28 Nov 01:42 (IM-THREAD, HisQu/datamodel-workflow#255): during a review the message box at the
// bottom doesn't show by default; it comes back when the reader scrolls to the end, or asks or corrects something. Outside
// reviews it shows as before. Johannes, 30 Nov 10:20 (IM-THREAD): the person can hide it themselves, for more room for the
// Run, and open it again. Fictional entries only.
const request = (number: number, response: Record<string, unknown>) =>
  ({
    number,
    author: { kind: "agent" },
    payload: { kind: "human_step_requested", response, inputs: [] },
  }) as unknown as ThreadEntry;
const review = request(21, { kind: "review_change_set", input: "change_set", talk: "agent" });
const collapse = (
  at: ThreadEntry | null,
  last: ComposerAct | null,
  { asked = false, agentAnswers = true, keptCollapsed = false } = {},
) => composerCollapse({ request: at, agentAnswers, last, asked, keptCollapsed });
const ask: ComposerAct = { by: "ask", focus: true };

it("collapses the message box while a review waits, until it is opened for that review", () => {
  expect(collapse(review, null)).toBe("review");
  expect(collapse(review, { by: "end", request: 21 })).toBeNull();
  expect(collapse(review, { by: "button", request: 21 })).toBeNull();
  // shows it as before without a waiting step, and at a person step that reviews nothing.
  expect(collapse(null, null)).toBeNull();
  expect(collapse(request(30, { kind: "text" }), null)).toBeNull();
  expect(collapse(request(31, { kind: "propose_change" }), null)).toBeNull();
});

it("collapses it again for a review that asks anew, as a talk renews it", () => {
  const renewed = request(25, { kind: "review_change_set", input: "change_set", talk: "agent" });
  expect(collapse(renewed, { by: "button", request: 21 })).toBe("review");
});

it("shows it during a review while the chat holds something asked about, so what was sent there is never hidden", () => {
  expect(collapse(review, null, { asked: true })).toBeNull();
});

it("leaves a Run no agent answers in as it was, also at a review or by the person's choice: there is no message box to collapse", () => {
  expect(collapse(review, null, { agentAnswers: false })).toBeNull();
  expect(collapse(null, null, { agentAnswers: false, keptCollapsed: true })).toBeNull();
});

it("keeps it collapsed by the person's choice everywhere, with or without a review", () => {
  expect(collapse(null, null, { keptCollapsed: true })).toBe("chosen");
  expect(collapse(request(30, { kind: "text" }), null, { keptCollapsed: true })).toBe("chosen");
  expect(collapse(review, null, { keptCollapsed: true })).toBe("chosen");
});

it("opens a box the person collapsed for an ask while the chat holds it, and for a correction while the Run stays at its step", () => {
  expect(collapse(null, ask, { keptCollapsed: true, asked: true })).toBeNull();
  expect(collapse(review, ask, { keptCollapsed: true, asked: true })).toBeNull();
  // Sent or emptied: the person's choice holds again.
  expect(collapse(null, ask, { keptCollapsed: true })).toBe("chosen");
  expect(collapse(review, { by: "correction", request: 21 }, { keptCollapsed: true })).toBeNull();
  expect(collapse(review, { by: "correction", request: 19 }, { keptCollapsed: true })).toBe("chosen");
});

it("lets a newer collapse by the person win over an older ask or opening (Sol re-check P2)", () => {
  expect(collapse(review, { by: "collapse" }, { keptCollapsed: true, asked: true })).toBe("chosen");
  expect(collapse(null, { by: "collapse" }, { keptCollapsed: true, asked: true })).toBe("chosen");
});
