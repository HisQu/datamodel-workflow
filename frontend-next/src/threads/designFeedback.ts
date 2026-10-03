import type { components } from "../api/schema.generated";
import type { RecordedRun, Thread } from "./threadTypes";

export type RecordedCheckpoint = components["schemas"]["RecordedCheckpointView"];

export function designFeedbackAvailable(thread: Thread, recording: RecordedRun, checkpoint: RecordedCheckpoint): boolean {
  const reference = checkpoint.result?.reference;
  const origin = reference?.origin;
  return Boolean(reference && (reference.kind === "extraction" || reference.kind === "verification") && origin
    && origin.thread_id === thread.thread_id && origin.attempt_id === thread.prepared?.run_id && origin.attempt_id === recording.prepared.run_id
    && checkpoint.run_id === origin.attempt_id && checkpoint.step_id === origin.stage_id && reference.sha256 === origin.sha256
    && recording.prepared.scope.owner_id === thread.owner_id && recording.prepared.scope.project_id === thread.project_id
    && recording.prepared.documents.length > 0 && !["queued", "running"].includes(thread.status));
}
