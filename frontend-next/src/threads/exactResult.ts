import type { ArtifactRef, RecordedRun } from "./threadTypes";

export function sameResultReference(left: ArtifactRef, right: ArtifactRef): boolean {
  if (left.kind !== right.kind || left.producer_id !== right.producer_id || left.sha256 !== right.sha256) return false;
  if (!left.origin || !right.origin) return !left.origin && !right.origin;
  return left.origin.thread_id === right.origin.thread_id && left.origin.attempt_id === right.origin.attempt_id
    && left.origin.item_id === right.origin.item_id && left.origin.stage_id === right.origin.stage_id && left.origin.sha256 === right.origin.sha256
    && left.origin.draft_revision === right.origin.draft_revision && left.origin.created_at === right.origin.created_at;
}

export function exactCheckpoint(recording: RecordedRun, reference: ArtifactRef) {
  const origin = reference.origin;
  if (!origin || recording.prepared.run_id !== origin.attempt_id) throw new Error("The recording does not match the selected result's attempt.");
  const checkpoint = recording.checkpoints.find(checkpoint => checkpoint.run_id === origin.attempt_id && checkpoint.step_id === origin.stage_id
    && checkpoint.result && sameResultReference(checkpoint.result.reference, reference));
  if (!checkpoint) throw new Error("The selected result's exact checkpoint and hash were not found in this recording.");
  return checkpoint;
}
