import { expect, it } from "vitest";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { resultOrigin, resultSummary } from "./resultSummary";

type Generation = Extraction["generation"];
type Decision = Extraction["decisions"][number];

const decision = (kind: Decision["kind"], curator: string, at: string): Decision => ({
  supersededBy: null,
  decisionId: `${curator}-${at}`,
  kind,
  curator,
  comment: "",
  at,
});
const review: Generation = {
  kind: "human_review",
  stepRequestEntry: 2,
  stepKey: "review",
  step: "step@v",
  reviewer: "user-ada",
  reviewedOutput: null,
  placement: { workflow: "review-flow@v3", key: "review" },
};

// Spec: Johannes, 12 Nov 10:50 (todo 3.1, "who made and who accepted it and when"): each accepted
// result in the release step names who made it and who accepted it, from its recorded facts only.
it("names the newest acceptance, whatever order the decisions come in", () => {
  const origin = resultOrigin({
    generation: review,
    decisions: [
      decision("accept", "user-ben", "2026-11-12T10:00:00Z"),
      decision("withdraw", "user-ben", "2026-11-12T11:00:00Z"),
      decision("accept", "user-cleo", "2026-11-12T12:00:00Z"),
      decision("accept", "user-dora", "2026-11-11T09:00:00Z"),
    ],
  });
  expect(origin).toEqual({
    made: { by: "review", reviewer: "user-ada" },
    accepted: { curator: "user-cleo", at: "2026-11-12T12:00:00Z" },
  });
  // says nobody accepted a result without an acceptance.
  expect(
    resultOrigin({ generation: review, decisions: [decision("reject", "user-ben", "2026-11-12T10:00:00Z")] }).accepted,
  ).toBeNull();
});

it("names the person who started an agent step, or the PC's person where nobody asked for it", () => {
  const agent = (requestedBy: string | null) =>
    ({ kind: "agent_turn", requestedBy, host: "user-host" }) as unknown as Generation;
  expect(resultOrigin({ generation: agent("user-ada"), decisions: [] }).made).toEqual({
    by: "agent",
    startedBy: "user-ada",
  });
  expect(resultOrigin({ generation: agent(null), decisions: [] }).made).toEqual({
    by: "agent",
    startedBy: "user-host",
  });
});

// Spec: the orchestrator, 16 Nov (the release's last look, ui-review P1): before a person
// confirms a release, each result names its document, its size, who made and accepted it, and
// the process schema and Run that produced it, from the result's own record.
it("names a result's document, size, process schema and Run from its own record", () => {
  const agent = {
    kind: "agent_turn",
    requestedBy: "user-ada",
    host: "user-host",
    workflow: "extract@v2",
  } as unknown as Generation;
  const instance = {
    source: "run-7#4",
    threadId: "run-7",
    document: "doc@v1",
    model: "content@c1",
    generation: agent,
    recordedAt: "2026-11-12T09:00:00Z",
    statements: [],
    instanceStatements: [{}, {}, {}],
    decisions: [decision("accept", "user-ben", "2026-11-12T10:00:00Z")],
  } as unknown as Extraction;
  expect(resultSummary(instance)).toEqual({
    source: "run-7#4",
    document: "doc@v1",
    kind: "instance_data",
    statements: 3,
    recordedAt: "2026-11-12T09:00:00Z",
    origin: {
      made: { by: "agent", startedBy: "user-ada" },
      accepted: { curator: "user-ben", at: "2026-11-12T10:00:00Z" },
    },
    run: "run-7",
    processSchema: "extract@v2",
  });
  const annotations = {
    ...instance,
    model: null,
    statements: [{}, {}],
    instanceStatements: [],
    generation: review,
  } as unknown as Extraction;
  expect(resultSummary(annotations)).toMatchObject({
    kind: "annotations",
    statements: 2,
    processSchema: "review-flow@v3",
    run: "run-7",
  });
  // A review recorded before W-13 names no placement, so no process schema either.
  const older = { ...annotations, generation: { ...review, placement: null } } as unknown as Extraction;
  expect(resultSummary(older).processSchema).toBeNull();
});
