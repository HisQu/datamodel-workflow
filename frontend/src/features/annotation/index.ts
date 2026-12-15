/**
 * Annotations and the evidence drawn on a text. Code outside the folder imports only what is
 * exported here (DR-A-08).
 */
/** Pointing at and choosing what a text's words support, shared by the text and what stands beside it (O-1). */
export type { EvidenceFocus, EvidenceMark } from "./textEvidence";
/** Placement consumed by Documents: global offsets become each segment's drawing coordinates. */
export { documentOffsetsOf, placeAnnotations, placeEvidence, type IndexedAnnotation } from "./annotationPlacement";
/** The names of a label list's labels, for a list a reader chooses from. */
export { labelMeaning, useLabelListNames, type LabelListNames } from "./useLabelListNames";
/** Colours for a list of label keys, each its own. */
export { createAnnotationLabelOptions } from "./annotationLabels";
export { sourceWords } from "./annotationLabelLayout";
