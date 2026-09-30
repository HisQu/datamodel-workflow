import type { OntologyViewerModel } from "../components/ontology/viewer/types";

export type OntologyMergeOperation = "add" | "merge" | "reject";
export type OntologyMergeSuggestionOperation = OntologyMergeOperation | "review";
export type OntologyMergeFieldAction = "add" | "replace" | "reject";

export interface OntologyMergeField {
  predicate_iri: string;
  predicate_label: string;
  action: OntologyMergeFieldAction;
  configured: boolean;
  source_value_count: number;
}

export interface OntologyRdfTerm {
  kind: "iri" | "literal" | "blank_node" | "unknown";
  value: string;
  language?: string | null;
  datatype_iri?: string | null;
}

export interface OntologyRdfTriple {
  subject: OntologyRdfTerm;
  predicate: OntologyRdfTerm;
  object: OntologyRdfTerm;
}

export interface OntologyMergeEntity {
  iri: string;
  label: string;
  entity_type: string;
  labels: string[];
  alt_labels: string[];
  definitions: string[];
  superclasses: string[];
  subproperties: string[];
  domains: string[];
  ranges: string[];
  merge_fields: OntologyMergeField[];
  triples: OntologyRdfTriple[];
  turtle: string;
}

export interface OntologyMatchConfidence {
  total: number;
  lexical: number;
  synonym: number;
  structural: number | null;
  explanation: string;
}

export interface OntologyMergeCandidate {
  entity: OntologyMergeEntity;
  confidence: OntologyMatchConfidence;
  same_fields: string[];
  different_fields: string[];
}

export interface OntologyMergeReviewRow {
  source: OntologyMergeEntity;
  suggestion: {
    operation: OntologyMergeSuggestionOperation;
    target_iri: string | null;
    confidence: OntologyMatchConfidence;
    rationale: string;
  };
  candidates: OntologyMergeCandidate[];
}

export interface OntologyMergeTargetDocument {
  id: string;
  label: string;
  filename: string;
}

export interface OntologyMergeReviewData {
  regest_id: string;
  version: string;
  target_ontology_version: string;
  target_documents: OntologyMergeTargetDocument[];
  explanation: string;
  prompts: { system: string; user: string };
  promptTokenReport?: Record<string, unknown>;
  snippet_viewer_model?: OntologyViewerModel;
  tbox: string;
  abox: string;
  rows: OntologyMergeReviewRow[];
  review_entity_count: number;
  broad_snippet_entity_count: number;
}

// a row looks like this:
// {
//   source: {
//     iri: "...",
//     label: "Hospital",
//     entity_type: "class",
//     merge_fields: [...],
//     triples: [...],
//     turtle: "..."
//   },
//   suggestion: {
//     operation: "merge",
//     target_iri: "...",
//     confidence: { total: 1.0 }
//   },
//   candidates: [
//     {
//       entity: { ... },
//       confidence: { total: 1.0 },
//       same_fields: [...],
//       different_fields: [...]
//     }
//   ]
// }

// with triples such as this:
// {
//   subject: { kind: "iri", value: "..." },
//   predicate: { kind: "iri", value: "..." },
//   object: {
//     kind: "literal",
//     value: "Hospital",
//     language: "de"
//   }
// }



// {
//   operation: "add" | "merge" | "reject" | "",
//   target_iri: string,
//   target_document?: string, // add only; merge updates all target documents containing the entity
//   fields: Record<predicateIri, "add" | "replace" | "reject"> // merge only
// }
export interface OntologyMergeDecisionState {
  operation: OntologyMergeOperation | "";
  target_iri: string;
  target_document?: string;
  fields: Record<string, OntologyMergeFieldAction>;
}

export interface OntologyMergeDecisionPayload {
  operation: OntologyMergeOperation;
  source_iri: string;
  target_iri?: string;
  target_document?: string;
  fields?: Record<string, OntologyMergeFieldAction>;
}

export interface OntologyMergeConflictTriple {
  subject: string;
  predicate: string;
  object: string;
}

export interface OntologyMergeConflict {
  conflict_id: string;
  kind: string;
  blocking: boolean;
  message: string;
  unresolved_iri: string;
  affected_triples: OntologyMergeConflictTriple[];
  resolution_options: string[];
}

export interface OntologyMergePatchSummary {
  applied_decision_count: number;
  entity_mappings: Record<string, string>;
  added_entities: string[];
  rejected_entities: string[];
  staged_additions_count: number;
  staged_removals_count: number;
  staged_additions: OntologyMergeConflictTriple[];
  staged_removals: OntologyMergeConflictTriple[];
}

export interface OntologyMergePrepareResponse {
  success: boolean;
  status: "conflicts" | "applied";
  can_apply: boolean;
  patch: OntologyMergePatchSummary;
  conflicts: OntologyMergeConflict[];
  decisions_path?: string;
  merged_ontology_ttl?: string;
  merged_ontology_files?: Record<string, string>;
  merged_ontology_path?: string;
  edited_snippet_tbox?: string;
  edited_snippet_abox?: string;
  ontology_id?: string;
  version?: string;
  snippet_persisted?: boolean;
  abox_persisted?: boolean;
  additions_applied?: number;
  removals_applied?: number;
  abox_dropped_triples?: number;
  abox_dropped_subjects?: string[];
  abox_transform_skipped?: boolean;
  message?: string;
  error?: string;
}
