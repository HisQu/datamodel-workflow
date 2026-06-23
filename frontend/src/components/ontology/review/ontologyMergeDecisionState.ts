import {
  OntologyMergeDecisionPayload,
  OntologyMergeDecisionState,
  OntologyMergeFieldAction,
  OntologyMergeReviewRow,
} from "../../../types/ontologyMergeReview";

// use source iri as key so that each review row has exactly one current decision
export function buildMergeFieldsForTarget(
  row: OntologyMergeReviewRow,
  targetIri: string
): Record<string, OntologyMergeFieldAction> {
  const candidate = row.candidates.find(
    (item) => item.entity.iri === targetIri
  );
  const sameFields = new Set(candidate?.same_fields || []);

  return row.source.merge_fields.reduce(
    (result, field) => {
      result[field.predicate_iri] = sameFields.has(field.predicate_iri)
        ? "reject" // if the predicate is in samefields we reject as no information changes
        : field.action;
      return result;
    },
    {} as Record<string, OntologyMergeFieldAction>
  );
}

export function buildInitialDecision(
  row: OntologyMergeReviewRow
): OntologyMergeDecisionState {
  const suggestedOperation =
    row.suggestion.operation === "review" ? "" : row.suggestion.operation;
  const targetIri =
    suggestedOperation === "merge" ? row.suggestion.target_iri || "" : "";
  return {
    operation: suggestedOperation,
    target_iri: targetIri,
    fields: buildMergeFieldsForTarget(row, targetIri),
  };
}

export function buildInitialDecisionMap(
  rows: OntologyMergeReviewRow[]
): Record<string, OntologyMergeDecisionState> {
  return Object.fromEntries(
    rows.map((row) => [row.source.iri, buildInitialDecision(row)])
  );
}

export function isDecisionComplete(decision: OntologyMergeDecisionState | undefined): boolean {
  if (!decision?.operation) {
    return false;
  }
  if (decision.operation !== "merge") {
    return true;
  }
  return Boolean(decision.target_iri);
}

export function areAllDecisionsComplete(
  rows: OntologyMergeReviewRow[],
  decisions: Record<string, OntologyMergeDecisionState>
): boolean {
  return rows.length > 0 && rows.every((row) => isDecisionComplete(decisions[row.source.iri]));
}

export function buildDecisionPayloads(
  rows: OntologyMergeReviewRow[],
  decisions: Record<string, OntologyMergeDecisionState>
): OntologyMergeDecisionPayload[] {
  if (!areAllDecisionsComplete(rows, decisions)) {
    throw new Error("Every review entity requires a complete decision.");
  }

  return rows.map((row) => {
    const decision = decisions[row.source.iri];
    // on merge send source, target, and for each field replace or reject (add is default)
    if (decision.operation === "merge") {
      const fields = Object.fromEntries(
        Object.entries(decision.fields).filter(([, action]) => action !== "add")
      );
      return {
        operation: "merge",
        source_iri: row.source.iri,
        target_iri: decision.target_iri,
        fields,
      };
    }
    // on add or reject just send source and operation 
    return {
      operation: decision.operation as "add" | "reject",
      source_iri: row.source.iri,
    };
  });
}
