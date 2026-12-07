import { expect, it } from "vitest";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { resultOrigin } from "./resultSummary";

type Generation = Extraction["generation"];
type Decision = Extraction["decisions"][number];

const decision = (kind: Decision["kind"], curator: string, at: string): Decision => ({ supersededBy: null, decisionId: `${curator}-${at}`, kind, curator, comment: "", at });
const review: Generation = { kind: "human_review", stepRequestEntry: 2, stepKey: "review", step: "step@v", reviewer: "user-ada", reviewedOutput: null, placement: { workflow: "review-flow@v3", key: "review" } };

// Spec: Johannes, 12 Nov 10:50 (todo 3.1, "who made and who accepted it and when"): each accepted
// result in the release step names who made it and who accepted it, from its recorded facts only.
it("names the newest acceptance, whatever order the decisions come in", () => {
  const origin = resultOrigin({
    generation: review,
    decisions: [decision("accept", "user-ben", "2026-11-12T10:00:00Z"), decision("withdraw", "user-ben", "2026-11-12T11:00:00Z"), decision("accept", "user-cleo", "2026-11-12T12:00:00Z"), decision("accept", "user-dora", "2026-11-11T09:00:00Z")],
  });
  expect(origin).toEqual({ made: { by: "review", reviewer: "user-ada" }, accepted: { curator: "user-cleo", at: "2026-11-12T12:00:00Z" } });
  // says nobody accepted a result without an acceptance.
  expect(resultOrigin({ generation: review, decisions: [decision("reject", "user-ben", "2026-11-12T10:00:00Z")] }).accepted).toBeNull();
});

it("names the person who started an agent step, or the PC's person where nobody asked for it", () => {
  const agent = (requestedBy: string | null) => ({ kind: "agent_turn", requestedBy, host: "user-host" }) as unknown as Generation;
  expect(resultOrigin({ generation: agent("user-ada"), decisions: [] }).made).toEqual({ by: "agent", startedBy: "user-ada" });
  expect(resultOrigin({ generation: agent(null), decisions: [] }).made).toEqual({ by: "agent", startedBy: "user-host" });
});
