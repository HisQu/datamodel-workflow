import type { OntologyMergeReviewRow } from "./types";

export function reviewRow(iri = "https://example.test/source"): OntologyMergeReviewRow {
  return {
    source: {
      iri, label: "Source person", entity_type: "class", labels: ["Source person"],
      alt_labels: [], definitions: [], superclasses: [], subproperties: [], domains: [],
      ranges: [], triples: [], turtle: "",
      merge_fields: [
        { predicate_iri: "same", predicate_label: "Label", action: "replace", configured: true, source_value_count: 1 },
        { predicate_iri: "different", predicate_label: "Definition", action: "replace", configured: true, source_value_count: 1 },
      ],
    },
    suggestion: {
      operation: "review", target_iri: null, rationale: "Reviewer choice required",
      confidence: { total: 0.7, lexical: 0.7, synonym: 0, structural: null, explanation: "Recorded fixture match" },
    },
    candidates: [{
      entity: {
        iri: "https://example.test/target", label: "Target person", entity_type: "class",
        labels: ["Target person"], alt_labels: [], definitions: [], superclasses: [],
        subproperties: [], domains: [], ranges: [], merge_fields: [], triples: [], turtle: "",
      },
      confidence: { total: 0.7, lexical: 0.7, synonym: 0, structural: null, explanation: "Recorded fixture match" },
      same_fields: ["same"], different_fields: ["different"],
    }],
  };
}
