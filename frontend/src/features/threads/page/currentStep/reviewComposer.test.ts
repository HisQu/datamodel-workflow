import { expect, it } from "vitest";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { composerShown, type ComposerOpening } from "./reviewComposer";

// Spec: Daniel, via Johannes, 28 Nov 01:42 (IM-THREAD, HisQu/datamodel-workflow#255): during a review the message box at the
// bottom doesn't show by default; it comes back when the reader scrolls to the end, or asks or corrects something. Outside
// reviews it shows as before. Fictional entries only.
const request = (number: number, response: Record<string, unknown>) =>
  ({ number, author: { kind: "agent" }, payload: { kind: "human_step_requested", response, inputs: [] } }) as unknown as ThreadEntry;
const review = request(21, { kind: "review_change_set", input: "change_set", talk: "agent" });
const shown = (at: ThreadEntry | null, opened: ComposerOpening | null, asked = false, agentAnswers = true) =>
  composerShown({ request: at, agentAnswers, opened, asked });

it("collapses the message box while a review waits, until it is opened for that review", () => {
  expect(shown(review, null, false)).toBe(false);
  expect(shown(review, { request: 21, by: "end" }, false)).toBe(true);
  expect(shown(review, { request: 21, by: "ask" }, false)).toBe(true);
});

it("collapses it again for a review that asks anew, as a talk renews it", () => {
  const renewed = request(25, { kind: "review_change_set", input: "change_set", talk: "agent" });
  expect(shown(renewed, { request: 21, by: "button" }, false)).toBe(false);
});

it("shows it during a review while the chat holds something asked about, so what was sent there is never hidden", () => {
  expect(shown(review, null, true)).toBe(true);
});

it("leaves a Run no agent answers in as it was, also at a review: there is no message box to collapse", () => {
  expect(shown(review, null, false, false)).toBe(true);
});

it("shows it as before without a waiting step, and at a person step that reviews nothing", () => {
  expect(shown(null, null, false)).toBe(true);
  expect(shown(request(30, { kind: "text" }), null, false)).toBe(true);
  expect(shown(request(31, { kind: "propose_change" }), null, false)).toBe(true);
});
