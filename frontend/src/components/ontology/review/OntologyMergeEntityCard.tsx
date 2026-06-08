import React, { useEffect, useMemo, useState } from "react";
import {
  OntologyMergeDecisionState,
  OntologyMergeEntity,
  OntologyMergeFieldAction,
  OntologyMergeOperation,
  OntologyMergeReviewRow,
} from "../../../types/ontologyMergeReview";
import { FORM_COMPACT_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../ui/formStyles";

interface OntologyMergeEntityCardProps {
  row: OntologyMergeReviewRow;
  decision: OntologyMergeDecisionState;
  disabled: boolean;
  t: (key: string, options?: Record<string, unknown>) => string;
  onDecisionChange: (decision: OntologyMergeDecisionState) => void;
  onSearchTargets: (sourceIri: string, query: string) => Promise<OntologyMergeEntity[]>;
}

export default function OntologyMergeEntityCard({
  row,
  decision,
  disabled,
  t,
  onDecisionChange,
  onSearchTargets,
}: OntologyMergeEntityCardProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<OntologyMergeEntity[]>([]);
  const [searching, setSearching] = useState(false);
  const [selectedTargetEntity, setSelectedTargetEntity] = useState<
    OntologyMergeEntity | undefined
  >(() =>
    row.candidates.find((candidate) => candidate.entity.iri === decision.target_iri)
      ?.entity
  );

  useEffect(() => {
    if (decision.operation !== "merge") {
      setSearchResults([]);
      setSearchQuery("");
      return;
    }
    if (!searchQuery.trim()) {
      setSearchResults([]);
      return;
    }
    const timeout = window.setTimeout(async () => {
      try {
        setSearching(true);
        setSearchResults(await onSearchTargets(row.source.iri, searchQuery));
      } finally {
        setSearching(false);
      }
    }, 250);
    return () => window.clearTimeout(timeout);
  }, [decision.operation, onSearchTargets, row.source.iri, searchQuery]);

  const targetOptions = useMemo(() => {
    const byIri = new Map<string, OntologyMergeEntity>();
    if (selectedTargetEntity) {
      byIri.set(selectedTargetEntity.iri, selectedTargetEntity);
    }
    row.candidates.forEach((candidate) => byIri.set(candidate.entity.iri, candidate.entity));
    searchResults.forEach((entity) => byIri.set(entity.iri, entity));
    return Array.from(byIri.values());
  }, [row.candidates, searchResults, selectedTargetEntity]);

  const selectedTarget = targetOptions.find(
    (target) => target.iri === decision.target_iri
  );

  useEffect(() => {
    const availableTarget = [
      ...row.candidates.map((candidate) => candidate.entity),
      ...searchResults,
    ].find((target) => target.iri === decision.target_iri);
    if (availableTarget) {
      setSelectedTargetEntity(availableTarget);
    }
  }, [decision.target_iri, row.candidates, searchResults]);

  const changeOperation = (operation: OntologyMergeOperation | "") => {
    onDecisionChange({
      ...decision,
      operation,
      target_iri:
        operation === "merge"
          ? decision.target_iri || row.suggestion.target_iri || row.candidates[0]?.entity.iri || ""
          : "",
    });
  };

  const changeField = (predicateIri: string, action: OntologyMergeFieldAction) => {
    onDecisionChange({
      ...decision,
      fields: { ...decision.fields, [predicateIri]: action },
    });
  };

  return (
    <article className="app-card space-y-4 p-4" data-testid={`merge-row-${row.source.iri}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="app-title break-words text-sm font-semibold">{row.source.label}</h3>
            <span className="app-chip px-2 py-0.5 text-[11px]">{row.source.entity_type}</span>
          </div>
          <p className="app-text-muted mt-1 break-all text-[11px]">{row.source.iri}</p>
        </div>
        <div className="text-right text-xs">
          <p className="app-text-muted">
            {t("ontologyReview.merge.proposed")}:{" "}
            <span className="app-text font-semibold">{row.suggestion.operation}</span>
          </p>
          <p className="app-text-muted">
            {t("ontologyReview.merge.score", {
              score: row.suggestion.confidence.total.toFixed(3),
            })}
          </p>
        </div>
      </div>

      <p className="app-text-muted text-xs">{row.suggestion.rationale}</p>
      <p className="app-text-muted text-[11px]">{row.suggestion.confidence.explanation}</p>

      <div className="grid gap-4 lg:grid-cols-2">
        <OntologyEntityBlock
          title={t("ontologyReview.merge.source")}
          entity={row.source}
          emptyText=""
        />
        <OntologyEntityBlock
          title={t("ontologyReview.merge.target")}
          entity={decision.operation === "merge" ? selectedTarget : undefined}
          emptyText={
            decision.operation === "merge"
              ? t("ontologyReview.merge.chooseTarget")
              : t("ontologyReview.merge.noTargetForOperation")
          }
        />
      </div>

      <label className="block text-xs font-semibold">
        {t("ontologyReview.merge.decision")}
        <select
          aria-label={t("ontologyReview.merge.decision")}
          value={decision.operation}
          onChange={(event) =>
            changeOperation(event.target.value as OntologyMergeOperation | "")
          }
          disabled={disabled}
          className={`${FORM_SELECT_CLASS} mt-1`}
        >
          <option value="">{t("ontologyReview.merge.chooseDecision")}</option>
          <option value="add">{t("ontologyReview.merge.operations.add")}</option>
          <option value="merge">{t("ontologyReview.merge.operations.merge")}</option>
          <option value="reject">{t("ontologyReview.merge.operations.reject")}</option>
        </select>
      </label>

      {decision.operation === "merge" ? (
        <div className="app-surface-muted space-y-4 rounded-md p-3">
          <label className="block text-xs font-semibold">
            {t("ontologyReview.merge.searchTargets")}
            <input
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              disabled={disabled}
              className={`${FORM_COMPACT_CONTROL_CLASS} mt-1`}
              placeholder={t("ontologyReview.merge.searchPlaceholder")}
            />
          </label>
          <label className="block text-xs font-semibold">
            {t("ontologyReview.merge.target")}
            <select
              aria-label={t("ontologyReview.merge.target")}
              value={decision.target_iri}
              onChange={(event) => {
                const targetIri = event.target.value;
                setSelectedTargetEntity(
                  targetOptions.find((target) => target.iri === targetIri)
                );
                onDecisionChange({ ...decision, target_iri: targetIri });
              }}
              disabled={disabled || searching}
              className={`${FORM_SELECT_CLASS} mt-1`}
            >
              <option value="">{t("ontologyReview.merge.chooseTarget")}</option>
              {targetOptions.map((target) => (
                <option key={target.iri} value={target.iri}>
                  {target.label} ({target.entity_type})
                </option>
              ))}
            </select>
          </label>

          <div>
            <h4 className="app-subsection-title mb-2">
              {t("ontologyReview.merge.fieldChoices")}
            </h4>
            <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
              {row.source.merge_fields.map((field) => {
                return (
                  <label key={field.predicate_iri} className="app-card-muted block p-2 text-xs">
                    <span className="font-semibold">{field.predicate_label}</span>
                    <span className="app-text-muted mt-1 block break-all font-mono text-[10px]">
                      {field.predicate_iri}
                    </span>
                    <select
                      value={decision.fields[field.predicate_iri] || "add"}
                      onChange={(event) =>
                        changeField(
                          field.predicate_iri,
                          event.target.value as OntologyMergeFieldAction
                        )
                      }
                      disabled={disabled}
                      className={`${FORM_SELECT_CLASS} mt-1`}
                    >
                      <option value="add">
                        {t("ontologyReview.merge.actions.add")}
                      </option>
                      <option value="replace">
                        {t("ontologyReview.merge.actions.replace")}
                      </option>
                      <option value="reject">
                        {t("ontologyReview.merge.actions.reject")}
                      </option>
                    </select>
                    <span className="app-text-muted mt-1 block">
                      {t("ontologyReview.merge.valueCount", {
                        count: field.source_value_count,
                      })}
                    </span>
                  </label>
                );
              })}
            </div>
          </div>

        </div>
      ) : null}

      {row.candidates.length > 0 ? (
        <details className="text-xs">
          <summary className="app-action-link cursor-pointer">
            {t("ontologyReview.merge.rankedCandidates", { count: row.candidates.length })}
          </summary>
          <div className="mt-2 space-y-1">
            {row.candidates.map((candidate) => (
              <div
                key={candidate.entity.iri}
                className="app-card-muted flex items-center justify-between gap-3 p-2"
              >
                <span className="min-w-0 break-all">
                  {candidate.entity.label} ({candidate.entity.iri})
                </span>
                <span className="shrink-0 font-mono">
                  {candidate.confidence.total.toFixed(3)}
                </span>
              </div>
            ))}
          </div>
        </details>
      ) : null}
    </article>
  );
}

function OntologyEntityBlock({
  title,
  entity,
  emptyText,
}: {
  title: string;
  entity?: OntologyMergeEntity;
  emptyText: string;
}) {
  return (
    <section className="app-card-muted min-w-0 p-3">
      <h4 className="app-subsection-title mb-2">{title}</h4>
      {entity ? (
        <>
          <p className="app-text mb-2 text-xs font-semibold">{entity.label}</p>
          <p className="app-text-muted mb-2 break-all text-[11px]">{entity.iri}</p>
          <pre className="app-code-panel max-h-72 overflow-auto whitespace-pre-wrap p-3 text-[11px]">
            {entity.turtle}
          </pre>
        </>
      ) : (
        <p className="app-text-muted text-xs">{emptyText}</p>
      )}
    </section>
  );
}
