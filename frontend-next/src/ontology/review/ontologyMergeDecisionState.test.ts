import { expect, test } from "vitest";
import { reviewRow } from "./reviewFixtures";
import { areAllDecisionsComplete, buildDecisionPayloads, buildInitialDecision, buildMergeFieldsForTarget } from "./ontologyMergeDecisionState";

test("an unresolved suggestion stays unresolved until a reviewer chooses its operation and target", () => {
  const row = reviewRow();
  const decision = buildInitialDecision(row);
  expect(areAllDecisionsComplete([row], { [row.source.iri]: decision })).toBe(false);
  expect(() => buildDecisionPayloads([row], { [row.source.iri]: decision })).toThrow();
  expect(areAllDecisionsComplete([row], { [row.source.iri]: { ...decision, operation: "add" } })).toBe(false);
  const add = { ...decision, operation: "add" as const, target_document: "model" };
  expect(buildDecisionPayloads([row], { [row.source.iri]: add })).toEqual([
    { source_iri: row.source.iri, operation: "add", target_document: "model" },
  ]);
});

test("merge preserves unchanged fields and emits only explicit non-add field choices", () => {
  const row = reviewRow();
  const target = row.candidates[0].entity.iri;
  const fields = buildMergeFieldsForTarget(row, target);
  expect(fields).toEqual({ same: "reject", different: "replace" });
  const decision = { operation: "merge" as const, target_iri: target, fields: { ...fields, extra: "add" as const } };
  expect(buildDecisionPayloads([row], { [row.source.iri]: decision })).toEqual([
    { source_iri: row.source.iri, operation: "merge", target_iri: target, fields },
  ]);
});
