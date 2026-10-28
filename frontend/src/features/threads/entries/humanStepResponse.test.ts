import { expect, it } from "vitest";
import type { HumanStepRequestedPayload } from "../../../api/threads/liveMessages";
import { decidedResultOf } from "./humanStepResponse";

const request = (input: HumanStepRequestedPayload["inputs"][number]): HumanStepRequestedPayload => ({
  kind: "human_step_requested", step_key: "accept", step: "fictional-step@1111111111111111111111111111111111111111", instructions: "Accept or reject it.",
  inputs: [input], response: { kind: "decide_results", input: "result" },
});

it("names the result an acceptance step decides: the reviewed output's entry, or the key it was given", () => {
  // Spec: ADR-0026 slice 3a; the server's `decided_result` reads the request the same way.
  const reviewed = request({
    slot: "result", from_entry: 12, part: "result", text: "",
    value: { output_kind: "instance_data", document: "fictional@v", model: "content@c", prefixes: "", statements: [] },
  } as HumanStepRequestedPayload["inputs"][number]);
  const started = request({ slot: "result", from_entry: null, part: null, text: "thread-b#7/r1", value: null });

  expect(decidedResultOf("thread-a", reviewed)).toBe("thread-a#12");
  expect(decidedResultOf("thread-a", started)).toBe("thread-b#7/r1");
  expect(decidedResultOf("thread-a", { ...started, response: { kind: "text" } })).toBeNull();
});
