import type { components } from "../api/schema.generated";
import { exactCheckpoint } from "./exactResult";
import { jsonObject, type RecordedRun } from "./threadTypes";

/** Project only the annotation producer's frozen guideline bindings. */
export function annotationClassLinks(recording: RecordedRun, checkpoint: components["schemas"]["RecordedCheckpointView"]) {
  const result = checkpoint.result;
  if (result?.reference.kind !== "annotations" || !result.reference.origin) return undefined;
  try {
    if (exactCheckpoint(recording, result.reference) !== checkpoint) return undefined;
  } catch {
    return undefined;
  }
  const step = recording.prepared.steps.find(step => step.id === checkpoint.step_id);
  if (step?.kind !== "annotate" || result.reference.producer_id !== step.id
    || result.reference.origin.sha256 !== result.reference.sha256) return undefined;
  const guidelines = step.context?.guidelines;
  if (!jsonObject(guidelines) || !jsonObject(guidelines.label_classes)) return undefined;
  const labelClasses = new Map<string, string>();
  for (const [label, iri] of Object.entries(guidelines.label_classes)) {
    if (!label || typeof iri !== "string" || !iri) return undefined;
    labelClasses.set(label, iri);
  }
  if (labelClasses.size === 0) return undefined;
  const snapshotClosure = recording.prepared.snapshot.closure_sha256;
  if (!snapshotClosure) return undefined;
  return { labelClasses: Object.fromEntries(labelClasses), snapshotClosure };
}
