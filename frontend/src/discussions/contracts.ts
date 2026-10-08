import type { components, operations } from "../threads/api.generated";
import type { Readable } from "openapi-typescript-helpers";
import { sameArtifactRef as sameReference } from "../types/artifactRef";

export type Schema = components["schemas"];
export type Thread = Schema["PublicThreadView"];
export type ThreadItem = Readable<Schema["PublicThreadItemView"]>;
export type Run = Schema["RecipeThread"];
export type Recording = Schema["RecordedRunView"];
export type Result = Schema["StepResult"];
export type Reference = Schema["ArtifactRef"];
export type DocumentTarget = Schema["DocumentRef"] | string;
export type ThreadQuery = NonNullable<operations["listing_api_threads_get"]["parameters"]["query"]>;

export { requireData } from "../api/useBackendClient";

export function requireOwner<T extends { owner_id: string }>(value: T, ownerId: string): T {
  if (value.owner_id !== ownerId) throw new Error("The response does not belong to this workspace.");
  return value;
}

export function recipeKey(choice: Schema["PromptStarter"]): string {
  const source = choice.source;
  return JSON.stringify([choice.recipe_id, source.scope, source.owner_id ?? null,
    source.repository, source.path, source.commit_sha]);
}

export { sameArtifactRef as sameReference } from "../types/artifactRef";

export function exactCheckpoint(recording: Recording, reference: Reference) {
  const origin = reference.origin;
  if (!origin || recording.prepared.run_id !== origin.attempt_id) throw new Error("The recording does not match this result's run.");
  const checkpoint = recording.checkpoints.find(item => item.run_id === origin.attempt_id
    && item.step_id === origin.stage_id && item.result && sameReference(item.result.reference, reference));
  if (!checkpoint) throw new Error("The exact recorded result was not found.");
  return checkpoint;
}

export function inputResult(recording: Recording, stepId: string, port: string): Result | undefined {
  const binding = recording.prepared.steps.find(step => step.id === stepId)?.inputs?.[port];
  if (!binding) return undefined;
  return [...recording.checkpoints].reverse().find(item => item.run_id === recording.prepared.run_id
    && item.step_id === binding)?.result ?? recording.prepared.bound_inputs?.[binding];
}

export function moveThread(order: string[], id: string, before: string): string[] {
  if (id === before || !order.includes(id) || !order.includes(before)) return order;
  const next = order.filter(value => value !== id);
  next.splice(next.indexOf(before), 0, id);
  return next;
}

export function objectPayload(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
