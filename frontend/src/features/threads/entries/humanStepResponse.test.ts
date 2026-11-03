import { expect, it } from "vitest";
import type { HumanStepRequestedPayload } from "../../../api/threads/liveMessages";
import { decidedResultOf, responseDefinition, reviewPartOf } from "./humanStepResponse";

const request = (input: HumanStepRequestedPayload["inputs"][number]): HumanStepRequestedPayload => ({
  kind: "human_step_requested", step_key: "accept", step: "fictional-step@1111111111111111111111111111111111111111", instructions: "Accept or reject it.",
  inputs: [input], response: { kind: "decide_results", input: "result" },
});

it("names the result an acceptance step decides: the reviewed output's path entry, or the key it was given", () => {
  // Spec: ADR-0026 slice 3a; the server's `decided_result` reads the request the same way.
  const reviewed = request({
    slot: "result", from_entry: 12, part: "result", text: "",
    value: { output_kind: "instance_data", document: "fictional@v", model: "content@c", prefixes: "", statements: [] },
  } as HumanStepRequestedPayload["inputs"][number]);
  const started = request({ slot: "result", from_entry: null, part: null, text: "thread-b#7/r1", value: null });

  expect(decidedResultOf(reviewed)).toEqual({ entry: 12 });
  expect(decidedResultOf(started)).toEqual({ key: "thread-b#7/r1" });
  expect(decidedResultOf({ ...started, response: { kind: "text" } })).toBeNull();
});

it("reads every review kind's common part: what it reviews, whether a comment is required, whether it offers a talk", () => {
  // Spec: proposal 0.8, O1, "How E2 is built" (Johannes, 3 Nov): one common review part, each kind adds its decisions.
  for (const kind of ["review_output", "review_change_set", "decide_results", "review_memory"]) {
    expect(reviewPartOf(responseDefinition({ kind, input: "reviewed", comment: "required", talk: "talk-step@1" }))).toEqual({
      input: "reviewed",
      commentRequired: true,
      talk: true,
    });
  }
  expect(reviewPartOf(responseDefinition({ kind: "review_memory", input: "memory" }))).toEqual({ input: "memory", commentRequired: false, talk: false });
  expect(reviewPartOf(responseDefinition({ kind: "text" }))).toBeNull();
});
