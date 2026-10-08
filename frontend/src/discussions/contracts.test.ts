import { exactCheckpoint, inputResult, moveThread, recipeKey, requireData, requireOwner, sameReference } from "./contracts";
import type { Recording, Reference, Result, Schema } from "./contracts";
import { annotationDraft, codepointOffset, utf16Offset } from "./AnnotationResult";
import { result as fixtureResult, recording as fixtureRecording, checkpoint, recipes, schema3Recipe } from "./fixtures.testSupport";
jest.mock("openapi-fetch", () => ({ __esModule: true, default: jest.fn() }));

const reference: Reference = { ...fixtureResult.reference, origin: { ...fixtureResult.reference.origin!, created_at: "2026-01-01T00:00:00Z" } };
const result: Result = { ...fixtureResult, reference };
const recording: Recording = { ...fixtureRecording, checkpoints: [checkpoint(result)] };

test("exact results include all origin fields and require the recorded attempt", () => {
  expect(sameReference(reference, { ...reference, origin: { ...reference.origin! } })).toBe(true);
  for (const field of ["thread_id", "attempt_id", "item_id", "stage_id", "sha256", "draft_revision", "created_at"] as const) {
    expect(sameReference(reference, { ...reference, origin: { ...reference.origin!, [field]: "changed" } })).toBe(false);
  }
  expect(exactCheckpoint(recording, reference).result).toBe(result);
  expect(() => exactCheckpoint({ ...recording, prepared: { ...recording.prepared, run_id: "another-run" } }, reference)).toThrow(/does not match/);
  expect(() => exactCheckpoint(recording, { ...reference, sha256: "different" })).toThrow(/not found/);
});

test("human targets follow frozen bindings and never use a checkpoint from another attempt", () => {
  expect(inputResult(recording, "review", "target")).toBe(result);
  expect(inputResult({ ...recording, checkpoints: [{ ...recording.checkpoints[0], run_id: "older-run" }] }, "review", "target")).toBeUndefined();
  const external = { ...result, reference: { ...reference, producer_id: "external" } };
  expect(inputResult({ prepared: { ...recording.prepared, bound_inputs: { draft: external } }, checkpoints: [] }, "review", "target")).toBe(external);
});

test("recipe choice identity preserves owner and source commit", () => {
  const recipe: Schema["PromptStarter"] = recipes[0];
  expect(recipeKey(recipe)).not.toBe(recipeKey({ ...recipe, source: { ...recipe.source, commit_sha: "two" } }));
  expect(recipeKey(recipe)).not.toBe(recipeKey({ ...recipe, source: { ...recipe.source, owner_id: "fictional-other" } }));
});

test("fixtures use schema 3 recipes and installed step kinds", () => {
  expect(schema3Recipe.schema_version).toBe(3);
  expect(schema3Recipe.steps.map(step => step.kind)).toEqual(["plan", "model", "review"]);
  expect(recording.prepared.recipe.steps).toEqual(schema3Recipe.steps);
});

test("manual order retains hidden saved IDs and rejects unknown moves", () => {
  const order = ["hidden", "a", "b", "unloaded"];
  expect(moveThread(order, "b", "a")).toEqual(["hidden", "b", "a", "unloaded"]);
  expect(moveThread(order, "unknown", "a")).toBe(order);
  expect(moveThread(order, "b", "b")).toBe(order);
});

test("owner mismatch is rejected and shared domain messages are preserved", () => {
  expect(() => requireOwner({ owner_id: "fictional-other" }, "fictional-owner")).toThrow(/does not belong/);
  expect(() => requireData({ error: { detail: { message: "The selected revision changed." } }, response: { ok: false, status: 409 } as Response })).toThrow("HTTP 409: The selected revision changed.");
});

test("annotation wire offsets remain codepoints while Patrick's editor uses UTF-16", () => {
  expect(utf16Offset("A😀B", 2)).toBe(3);
  expect(codepointOffset("A😀B", 3)).toBe(2);
  expect(utf16Offset("A😀B", 3)).toBe(4);
  expect(codepointOffset("A😀B", 4)).toBe(3);
  expect(() => codepointOffset("A😀B", 2)).toThrow("UTF-16 offset splits a surrogate pair");
  expect(() => utf16Offset("A😀B", 4)).toThrow("Invalid codepoint offset");
  expect(annotationDraft({ header: [{ type: "Person", value: "A", start: 0, end: 1 }], subentries: [] })).toBeDefined();
  expect(annotationDraft({ header: [{ type: 7, value: "A" }], subentries: [] })).toBeUndefined();
});
