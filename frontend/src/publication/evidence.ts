import { sameArtifactRef } from "../types/artifactRef";
import type { ArtifactRef, RecordedRunView, Schema } from "./types";

function object(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

export function recordedReference(value: unknown): value is ArtifactRef {
  if (!object(value) || typeof value.kind !== "string" || typeof value.producer_id !== "string" || typeof value.sha256 !== "string") return false;
  const origin = value.origin;
  return object(origin) && ["thread_id", "attempt_id", "item_id", "stage_id", "sha256"].every(key => typeof origin[key] === "string")
    && origin.sha256 === value.sha256 && (origin.draft_revision == null || typeof origin.draft_revision === "number")
    && (origin.created_at == null || typeof origin.created_at === "string");
}

export function recordedResults(recording: RecordedRunView, kind: string): Schema["StepResult"][] {
  return recording.checkpoints.flatMap(checkpoint => checkpoint.result && checkpoint.report.valid && checkpoint.result.report.valid
    && checkpoint.result.reference.kind === kind && recordedReference(checkpoint.result.reference)
    && checkpoint.run_id === recording.prepared.run_id && checkpoint.result.reference.origin?.attempt_id === checkpoint.run_id
    && checkpoint.result.reference.origin.stage_id === checkpoint.step_id ? [checkpoint.result] : []);
}

/** Publication requires a recorded owning person's acceptance of this exact model. */
export function acceptedModels(recording: RecordedRunView, ownerId: string): Schema["StepResult"][] {
  if (recording.prepared.scope.owner_id !== ownerId) return [];
  return recordedResults(recording, "model").filter(model => recording.checkpoints.some(checkpoint => {
    const receipt = checkpoint.result;
    return checkpoint.run_id === recording.prepared.run_id && checkpoint.report.valid && receipt?.report.valid && receipt.reference.kind === "accepted"
      && receipt.payload.actor_id === ownerId && checkpoint.actor_id === ownerId && checkpoint.actor_mode === "person"
      && typeof receipt.payload.operation_id === "string" && receipt.payload.operation_id.length > 0
      && recordedReference(receipt.payload.target) && sameArtifactRef(receipt.payload.target, model.reference);
  }));
}

export function reviewedPilotResults(recording: RecordedRunView, ownerId: string): Schema["StepResult"][] {
  if (recording.prepared.scope.owner_id !== ownerId || recording.prepared.documents.length !== 1) return [];
  return recordedResults(recording, "extraction").filter(result => recording.checkpoints.some(checkpoint => {
    const review = checkpoint.result;
    return checkpoint.run_id === recording.prepared.run_id && checkpoint.report.valid && review?.report.valid && review.reference.kind === "decision"
      && checkpoint.actor_id === ownerId && checkpoint.actor_mode === "person" && review.payload.actor_id === ownerId
      && review.payload.decision === "accept" && recordedReference(review.payload.target)
      && sameArtifactRef(review.payload.target, result.reference);
  }));
}

export function shapeReviewText(model: Schema["StepResult"]): string {
  return [typeof model.payload.shapes === "string" ? model.payload.shapes : "",
    typeof model.payload.shape_removals_nt === "string" && model.payload.shape_removals_nt.trim()
      ? `\n# Explicit shape removals (N-Triples)\n${model.payload.shape_removals_nt}` : ""].join("");
}
