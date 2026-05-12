import type { TFunction } from "i18next";

const BATCH_MESSAGE_KEY_MAP: Record<string, string> = {
  "E2E workflow completed successfully.": "batch.messages.completed",
  "E2E workflow skipped: existing ontology for this version was reused.":
    "batch.messages.reusedOntology",
  "Existing annotation reused.": "batch.messages.existingAnnotationReused",
  "Annotation stage skipped (include_annotations=false).":
    "batch.messages.annotationStageSkipped",
  "No existing annotation found for reuse.":
    "batch.messages.noExistingAnnotationForReuse",
};

export function localizeBatchBackendMessage(
  t: TFunction,
  message: string | null | undefined,
): string {
  const normalized = String(message || "").trim();
  if (!normalized) {
    return t("common.errorUnknown");
  }
  const mappedKey = BATCH_MESSAGE_KEY_MAP[normalized];
  if (!mappedKey) {
    return normalized;
  }
  return t(mappedKey);
}
