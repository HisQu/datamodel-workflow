import { batchRequest, type BatchInputs } from "./batchRequest";
import { graph, result, source } from "./fixtures.testSupport";

function inputs(overrides: Partial<BatchInputs> = {}): BatchInputs {
  return { ownerId: "demo-owner", branch: "main", recipe: graph.recipe, documents: ["letter-7", "letter-8"],
    intent: "Check fictional letters", references: JSON.stringify({ "external.prior": result }), selection: null, resultAlias: "", ...overrides };
}

test("ordinary batches share the recipe and automation with exact intermediate input selectors", () => {
  const request = batchRequest(inputs({ automation: { automatic_acceptance: true } }));
  expect(request).toMatchObject({ recipe_id: "check", document_ids: ["letter-7", "letter-8"], automation: { automatic_acceptance: true },
    member_inputs: { "letter-7": { artifact_inputs: { "external.prior": { thread_id: result.origin!.thread_id,
      item_id: result.origin!.item_id, stage_id: result.origin!.stage_id, sha256: result.sha256 } } } } });
  expect(request).not.toHaveProperty("task");
});

test("personal recipe batches pin the saved commit", () => {
  const request = batchRequest(inputs({ recipe: { ...graph.recipe, source: { ...source, scope: "personal", owner_id: "demo-owner" } } }));
  expect(request.personal_prompt).toEqual({ owner_id: "demo-owner", set_id: "check", commit_sha: source.commit_sha });
});

test("recorded context is never silently replaced with current source context for a batch", () => {
  expect(() => batchRequest(inputs({ contextReference: result }))).toThrow("batch API cannot carry recorded context");
});

test("an unbound selected model authority cannot disappear from a batch request", () => {
  expect(() => batchRequest(inputs({ recipe: { ...graph.recipe, external_inputs: { model: "*" } }, authority: result })))
    .toThrow("Bind the selected exact model authority");
});

test("non-recorded candidate authorities remain single-run inputs", () => {
  expect(() => batchRequest(inputs({ references: JSON.stringify({ "external.model": { kind: "candidate", producer_id: "candidate", sha256: "a".repeat(64) } }) })))
    .toThrow("exact recorded producer");
});
