import type { components } from "../api/schema.generated";
import type { Readable, Writable } from "openapi-typescript-helpers";

export type ArtifactRef = components["schemas"]["ArtifactRef"];
export type DocumentRef = components["schemas"]["DocumentRef"];
export type OntologyPin = components["schemas"]["OntologyPin"];
export type Thread = components["schemas"]["RecipeThread"];
export type ThreadItem = Readable<components["schemas"]["PublicThreadItemView"]>;
export type RecordedRun = components["schemas"]["RecordedRunView"];
export type StepResult = components["schemas"]["StepResult"];
export type RunNodes = components["schemas"]["RunNodes"];
export type RunNode = components["schemas"]["RunNode"];
export type StepView = components["schemas"]["StepView"];
export type RunRecipe = Writable<components["schemas"]["RunRecipe"]>;
export type PreparedRun = components["schemas"]["PreparedRun"];
export type JsonValue = components["schemas"]["JsonValue"];
export type Reference = ArtifactRef | DocumentRef;

export function jsonObject(value: unknown): value is Record<string, JsonValue> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function inputResult(recording: RecordedRun | undefined, nodeId: string, port: string): StepResult | undefined {
  const binding = recording?.prepared.steps.find(step => step.id === nodeId)?.inputs?.[port];
  if (!binding || !recording) return undefined;
  return [...recording.checkpoints].reverse().find(checkpoint => checkpoint.step_id === binding)?.result ?? recording.prepared.bound_inputs?.[binding];
}
