import { useEffect, useMemo, useRef, useState } from "react";
import {
  OntologyMergeDecisionState,
  OntologyMergeEntity,
  OntologyMergeFieldAction,
  OntologyMergeOperation,
  OntologyMergeReviewRow,
  OntologyMergeTargetDocument,
  OntologyRdfTerm,
  OntologyRdfTriple,
} from "./types";
import { FORM_SELECT_CLASS } from "../../ui/formStyles";
import { buildMergeFieldsForTarget } from "./ontologyMergeDecisionState";

interface OntologyMergeEntityCardProps {
  row: OntologyMergeReviewRow;
  decision?: OntologyMergeDecisionState;
  targetDocuments?: OntologyMergeTargetDocument[];
  disabled?: boolean;
  readOnly?: boolean;
  t: (key: string, options?: Record<string, unknown>) => string;
  onDecisionChange?: (decision: OntologyMergeDecisionState) => void;
}

export default function OntologyMergeEntityCard({
  row,
  decision = { operation: "", target_iri: "", fields: {} },
  targetDocuments = [],
  disabled = false,
  readOnly = false,
  t,
  onDecisionChange,
}: OntologyMergeEntityCardProps) {
  const [activePredicateIri, setActivePredicateIri] = useState<string | null>(
    null
  );
  const bestCandidate = row.candidates[0];
  const targetOptions = row.candidates.map((candidate) => candidate.entity);
  const selectedTarget = readOnly ? bestCandidate?.entity : targetOptions.find(
    (target) => target.iri === decision.target_iri
  );
  // find selected candidate
  const selectedCandidate = row.candidates.find(
    (candidate) => candidate.entity.iri === decision.target_iri
  );
  // for the selected candidate find the fields that are different compared to source
  const differentFields = useMemo(
    () => new Set(selectedCandidate?.different_fields || []),
    [selectedCandidate]
  );
  // only show fields that differ between source and selected target
  const visibleMergeFields = row.source.merge_fields.filter((field) =>
    differentFields.has(field.predicate_iri)
  );
  const namespaceByIri = useMemo(
    () =>
      buildNamespaceIndex(
        row.source.iri,
        row.source.turtle,
        selectedTarget?.turtle
      ),
    [row.source.iri, row.source.turtle, selectedTarget?.turtle]
  );

  useEffect(() => {
    if (activePredicateIri && !differentFields.has(activePredicateIri)) {
      setActivePredicateIri(null);
    }
  }, [activePredicateIri, differentFields]);

  const changeOperation = (operation: OntologyMergeOperation | "") => {
    const targetIri =
      operation === "merge"
        ? decision.target_iri ||
          row.suggestion.target_iri ||
          row.candidates[0]?.entity.iri ||
          ""
        : "";
    const targetDocument =
      operation === "add"
        ? decision.target_document || targetDocuments[0]?.id || ""
        : "";
    onDecisionChange?.({
      ...decision,
      operation,
      target_iri: targetIri,
      target_document: targetDocument,
      fields:
        operation === "merge"
          ? buildMergeFieldsForTarget(row, targetIri)
          : decision.fields,
    });
  };

  const changeField = (predicateIri: string, action: OntologyMergeFieldAction) => {
    onDecisionChange?.({
      ...decision,
      fields: { ...decision.fields, [predicateIri]: action },
    });
  };

  return (
    <article className="app-card space-y-4 p-4" data-testid={`merge-row-${row.source.iri}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="app-title break-words text-sm font-semibold">{row.source.label}</h3>
            <span className="app-chip px-2 py-0.5 text-[11px]">{row.source.entity_type}</span>
          </div>
          {bestCandidate ? (
            <p className="app-text-muted mt-1 text-xs">
              {t("ontologyReview.merge.mostSimilarEntity")}:{" "}
              <span className="app-text font-semibold">
                {bestCandidate.entity.label}
              </span>{" "}

            </p>
          ) : null}
          {row.candidates.length > 0 ? (
            <details className="mt-1 text-xs">
              <summary className="app-action-link cursor-pointer">
                {t("ontologyReview.merge.rankedCandidates", {
                  count: row.candidates.length,
                })}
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

      {readOnly && <p className="app-text-muted text-xs">{row.suggestion.rationale}</p>}

      <div className="grid gap-4 lg:grid-cols-2">
        <OntologyEntityBlock
          title={t("ontologyReview.merge.source")}
          entity={row.source}
          emptyText=""
          activePredicateIri={activePredicateIri}
          namespaceByIri={namespaceByIri}
          missingPredicateText={t("ontologyReview.merge.noPredicateValue")}
        />
        <OntologyEntityBlock
          title={t("ontologyReview.merge.target")}
          entity={readOnly || decision.operation === "merge" ? selectedTarget : undefined}
          emptyText={
            readOnly ? t("modelReview.noCandidates") : decision.operation === "merge"
              ? t("ontologyReview.merge.chooseTarget")
              : t("ontologyReview.merge.noTargetForOperation")
          }
          activePredicateIri={activePredicateIri}
          namespaceByIri={namespaceByIri}
          missingPredicateText={t("ontologyReview.merge.noPredicateValue")}
        />
      </div>

      {!readOnly && <><label className="block text-xs font-semibold">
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

      {decision.operation === "add" ? (
        <div className="app-surface-muted rounded-md p-3">
          <label className="block text-xs font-semibold">
            {t("ontologyReview.merge.addTargetDocument")}
            <select
              aria-label={t("ontologyReview.merge.addTargetDocument")}
              value={decision.target_document || ""}
              onChange={(event) =>
                onDecisionChange?.({
                  ...decision,
                  target_document: event.target.value,
                })
              }
              disabled={disabled || !targetDocuments.length}
              className={`${FORM_SELECT_CLASS} mt-1`}
            >
              <option value="">
                {targetDocuments.length
                  ? t("ontologyReview.merge.chooseAddTarget")
                  : t("ontologyReview.merge.noTargetDocuments")}
              </option>
              {targetDocuments.map((document) => (
                <option key={document.id} value={document.id}>
                  {document.label} ({document.filename})
                </option>
              ))}
            </select>
          </label>
        </div>
      ) : null}

      {decision.operation === "merge" ? (
        <div className="app-surface-muted space-y-4 rounded-md p-3">
          <label className="block text-xs font-semibold">
            {t("ontologyReview.merge.target")}
            <select
              aria-label={t("ontologyReview.merge.target")}
              value={decision.target_iri}
              onChange={(event) => {
                const targetIri = event.target.value;
                onDecisionChange?.({
                  ...decision,
                  target_iri: targetIri,
                  fields: buildMergeFieldsForTarget(row, targetIri),
                });
              }}
              disabled={disabled}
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
            {!selectedCandidate ? (
              <p className="app-text-muted text-xs">
                {t("ontologyReview.merge.chooseTarget")}
              </p>
            ) : visibleMergeFields.length ? (
              <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
                {visibleMergeFields.map((field) => {
                  const isActive =
                    activePredicateIri === field.predicate_iri;
                  return (
                    <div
                      key={field.predicate_iri}
                      className={`app-card-muted cursor-pointer p-2 text-xs transition-colors ${
                        isActive ? "app-warning-highlight" : ""
                      }`}
                      onClick={() =>
                        setActivePredicateIri((current) =>
                          current === field.predicate_iri
                            ? null
                            : field.predicate_iri
                        )
                      }
                    >
                      <button
                        type="button"
                        className="block w-full text-left font-mono font-semibold"
                        onClick={(event) => {
                          event.stopPropagation();
                          setActivePredicateIri((current) =>
                            current === field.predicate_iri
                              ? null
                              : field.predicate_iri
                          );
                        }}
                      >
                        {compactIri(field.predicate_iri, namespaceByIri)}
                      </button>
                      <select
                        aria-label={`${t("ontologyReview.merge.fieldChoices")}: ${compactIri(field.predicate_iri, namespaceByIri)}`}
                        value={decision.fields[field.predicate_iri] || "add"}
                        onClick={(event) => event.stopPropagation()}
                        onChange={(event) => {
                          setActivePredicateIri(field.predicate_iri);
                          changeField(
                            field.predicate_iri,
                            event.target.value as OntologyMergeFieldAction
                          );
                        }}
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
                    </div>
                  );
                })}
              </div>
            ) : (
              <p className="app-text-muted text-xs">
                {t("ontologyReview.merge.noFieldDifferences")}
              </p>
            )}
          </div>

        </div>
      ) : null}
      </>}
    </article>
  );
}

function OntologyEntityBlock({
  title,
  entity,
  emptyText,
  activePredicateIri,
  namespaceByIri,
  missingPredicateText,
}: {
  title: string;
  entity?: OntologyMergeEntity;
  emptyText: string;
  activePredicateIri: string | null;
  namespaceByIri: Map<string, string>;
  missingPredicateText: string;
}) {
  return (
    <section className="app-card-muted min-w-0 p-3">
      <h4 className="app-subsection-title mb-2">{title}</h4>
      {entity ? (
        <>
          <p className="app-text mb-2 text-xs font-semibold">{entity.label}</p>
          <p className="app-text-muted mb-2 break-all text-[11px]">{entity.iri}</p>
          <OntologyEntityTriples
            entity={entity}
            activePredicateIri={activePredicateIri}
            namespaceByIri={namespaceByIri}
            missingPredicateText={missingPredicateText}
          />
        </>
      ) : (
        <p className="app-text-muted text-xs">{emptyText}</p>
      )}
    </section>
  );
}

function OntologyEntityTriples({
  entity,
  activePredicateIri,
  namespaceByIri,
  missingPredicateText,
}: {
  entity: OntologyMergeEntity;
  activePredicateIri: string | null;
  namespaceByIri: Map<string, string>;
  missingPredicateText: string;
}) {
  const triplesPanelRef = useRef<HTMLDivElement>(null);
  const groups = groupTriplesByPredicate(entity.triples);
  const hasActivePredicate = activePredicateIri
    ? groups.some((group) => group.predicateIri === activePredicateIri)
    : false;

  useEffect(() => {
    if (!activePredicateIri) {
      return;
    }
    triplesPanelRef.current
      ?.querySelector('[data-active-predicate="true"]')
      ?.scrollIntoView({ block: "nearest" });
  }, [activePredicateIri, entity.iri]);

  return (
    <div
      ref={triplesPanelRef}
      className="app-code-panel max-h-72 space-y-1 overflow-auto p-3 font-mono text-[11px]"
    >
      {groups.map((group, groupIndex) => (
        <PredicateGroup
          key={group.predicateIri}
          predicateIri={group.predicateIri}
          objects={group.objects}
          isActive={group.predicateIri === activePredicateIri}
          isLast={groupIndex === groups.length - 1}
          namespaceByIri={namespaceByIri}
        />
      ))}
      {activePredicateIri && !hasActivePredicate ? (
        <div
          data-active-predicate="true"
          className="app-warning-highlight grid grid-cols-[minmax(7rem,auto)_1fr] gap-x-3 rounded px-2 py-1"
        >
          <span className="app-warning-highlight-text font-semibold">
            {compactIri(activePredicateIri, namespaceByIri)}
          </span>
          <span className="app-warning-highlight-text italic opacity-80">
            {missingPredicateText}
          </span>
        </div>
      ) : null}
    </div>
  );
}

function PredicateGroup({
  predicateIri,
  objects,
  isActive,
  isLast,
  namespaceByIri,
}: {
  predicateIri: string;
  objects: OntologyRdfTerm[];
  isActive: boolean;
  isLast: boolean;
  namespaceByIri: Map<string, string>;
}) {
  return (
    <div
      data-active-predicate={isActive ? "true" : undefined}
      className={`grid grid-cols-[minmax(7rem,auto)_1fr] gap-x-3 rounded px-2 py-1 ${
        isActive ? "app-warning-highlight" : ""
      }`}
    >
      <span
        className={
          isActive
            ? "app-warning-highlight-text font-semibold"
            : ""
        }
      >
        {compactIri(predicateIri, namespaceByIri)}
      </span>
      <span className="min-w-0 break-words">
        {objects.map((object, objectIndex) => {
          const isLastObject = objectIndex === objects.length - 1;
          const punctuation = isLastObject
            ? isLast
              ? "."
              : ";"
            : ",";
          return (
            <span
              key={`${formatTerm(object, namespaceByIri)}-${objectIndex}`}
              className="block"
            >
              {formatTerm(object, namespaceByIri)}
              {punctuation}
            </span>
          );
        })}
      </span>
    </div>
  );
}

function groupTriplesByPredicate(
  triples: OntologyRdfTriple[]
): Array<{ predicateIri: string; objects: OntologyRdfTerm[] }> {
  const objectsByPredicate = new Map<string, OntologyRdfTerm[]>();

  for (const triple of triples) {
    const predicateIri = triple.predicate.value;
    const objects = objectsByPredicate.get(predicateIri) || [];
    objects.push(triple.object);
    objectsByPredicate.set(predicateIri, objects);
  }

  return Array.from(objectsByPredicate, ([predicateIri, objects]) => ({
    predicateIri,
    objects,
  }));
}

function formatTerm(
  term: OntologyRdfTerm,
  namespaceByIri: Map<string, string>
): string {
  if (term.kind === "iri") {
    return compactIri(term.value, namespaceByIri);
  }
  if (term.kind === "blank_node") {
    return `_:${term.value}`;
  }
  if (term.kind === "literal") {
    const escapedValue = term.value
      .replace(/\\/g, "\\\\")
      .replace(/"/g, '\\"')
      .replace(/\n/g, "\\n");
    const suffix = term.language
      ? `@${term.language}`
      : term.datatype_iri
        ? `^^${compactIri(term.datatype_iri, namespaceByIri)}`
        : "";
    return `"${escapedValue}"${suffix}`;
  }
  return term.value;
}

function buildNamespaceIndex(
  defaultEntityIri: string,
  ...turtles: Array<string | undefined>
): Map<string, string> {
  const namespaceByIri = new Map<string, string>([
    ["http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdf"],
    ["http://www.w3.org/2000/01/rdf-schema#", "rdfs"],
    ["http://www.w3.org/2002/07/owl#", "owl"],
    ["http://www.w3.org/2004/02/skos/core#", "skos"],
    ["http://www.w3.org/2001/XMLSchema#", "xsd"],
  ]);
  const defaultNamespace = namespaceOf(defaultEntityIri);
  if (defaultNamespace) {
    namespaceByIri.set(defaultNamespace, "");
  }

  const prefixPattern = /(?:@prefix|prefix)\s+([^:\s]*):\s*<([^>]+)>/gi;
  for (const turtle of turtles) {
    if (!turtle) {
      continue;
    }
    prefixPattern.lastIndex = 0;
    let match = prefixPattern.exec(turtle);
    while (match) {
      const prefix = match[1];
      const namespaceIri = match[2];
      if (!namespaceByIri.has(namespaceIri) || prefix === "") {
        namespaceByIri.set(namespaceIri, prefix);
      }
      match = prefixPattern.exec(turtle);
    }
  }

  return namespaceByIri;
}

function namespaceOf(iri: string): string | null {
  const hashIndex = iri.lastIndexOf("#");
  const slashIndex = iri.lastIndexOf("/");
  const separatorIndex = Math.max(hashIndex, slashIndex);
  return separatorIndex >= 0 ? iri.slice(0, separatorIndex + 1) : null;
}

// transform a namespace iri into a prefix if available, otherwise 
// return the full iri in angle brackets. Known prefixes are only added 
// manually right now
function compactIri(iri: string, namespaceByIri: Map<string, string>): string {
  if (iri === "http://www.w3.org/1999/02/22-rdf-syntax-ns#type") {
    return "a";
  }

  const match = Array.from(namespaceByIri.entries())
    .filter(([namespaceIri]) => iri.startsWith(namespaceIri))
    .sort(([left], [right]) => right.length - left.length)[0];
  if (!match) {
    return `<${iri}>`;
  }

  const [namespaceIri, prefix] = match;
  return `${prefix}:${iri.slice(namespaceIri.length)}`;
}
