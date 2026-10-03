import type { components } from "../../api/schema.generated";

export type OntologyMergeDecisionPayload = components["schemas"]["OntologyMergeDecision"];
export type OntologyMergeOperation = OntologyMergeDecisionPayload["operation"];
export type OntologyMergeField = components["schemas"]["MergeField"];
export type OntologyMergeFieldAction = OntologyMergeField["action"];
export type OntologyMergeEntity = components["schemas"]["MergeEntity"];
export type OntologyMergeReviewRow = components["schemas"]["MergeReviewRow"];
export type OntologyMergeReviewData = components["schemas"]["OntologyMergeReviewData"];
export type OntologyMergeTargetDocument = components["schemas"]["MergeTargetDocument"];
export type OntologyMergeConflict = components["schemas"]["MergeConflict"];
export type OntologyRdfTerm = components["schemas"]["MergeRdfTerm"];
export type OntologyRdfTriple = components["schemas"]["MergeRdfTriple"];

// Editable selection state can be incomplete before producing a typed decision.
export interface OntologyMergeDecisionState {
  operation: OntologyMergeOperation | "";
  target_iri: string;
  target_document?: string;
  fields: Record<string, OntologyMergeFieldAction>;
}

// A viewer can show a raw saved snippet while its structured model is unavailable.
export type ReviewSnippetData = Pick<OntologyMergeReviewData,
  "tbox" | "rows" | "review_entity_count" | "target_ontology_version" | "regest_id" | "version"
> & Partial<Pick<OntologyMergeReviewData, "snippet_viewer_model">>;
