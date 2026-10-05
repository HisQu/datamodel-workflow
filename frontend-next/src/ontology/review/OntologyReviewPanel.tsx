import { useRef } from "react";
import type { OntologyMergeConflict, OntologyMergeDecisionState, OntologyMergeReviewData, OntologyMergeReviewRow } from "./types";
import AppButton from "../../ui/AppButton";
import OntologyMergeEntityCard from "./OntologyMergeEntityCard";
import OntologyReviewSnippetViewer from "./OntologyReviewSnippetViewer";
import { areAllDecisionsComplete, isDecisionComplete } from "./ontologyMergeDecisionState";
import type { InternalLinkEvent } from '../../ui/internalLink';

export interface OntologyReviewPanelProps {
  t: (key: string, options?: Record<string, unknown>) => string;
  data: OntologyMergeReviewData;
  disabled?: boolean;
  submitting: boolean;
  conflicts: readonly OntologyMergeConflict[];
  decisions: Record<string, OntologyMergeDecisionState>;
  onDecisionChange: (sourceIri: string, decision: OntologyMergeDecisionState) => void;
  onPrepareMerge: () => void;
  onOpenEntity?: (iri: string, event?: InternalLinkEvent) => void;
}

/** Package suggestions remain facts to inspect; no human decision is invented. */
export function OntologyMatchReview({ rows, t }: {
  rows: readonly OntologyMergeReviewRow[];
  t: OntologyReviewPanelProps["t"];
}) {
  return <section aria-label={t("modelReview.matches")} className="space-y-3">
    <h3>{t("modelReview.matches")}</h3>
    <p>{t("modelReview.readOnlyMatches")}</p>
    {rows.length === 0 && <p>{t("modelReview.noMatches")}</p>}
    {rows.map(row => <OntologyMergeEntityCard key={row.source.iri} row={row} readOnly t={t} />)}
  </section>;
}

/** Local decision controls prepare a draft; they neither save nor approve a result. */
export default function OntologyReviewPanel({ t, data, disabled = false, submitting, conflicts,
  decisions, onDecisionChange, onPrepareMerge, onOpenEntity }: OntologyReviewPanelProps) {
  const cards = useRef<Record<string, HTMLDivElement | null>>({});
  const lastJumped = useRef<string | null>(null);
  const unresolved = data.rows.filter(row => !isDecisionComplete(decisions[row.source.iri]));
  function jump(iri: string) {
    lastJumped.current = iri;
    const card = cards.current[iri];
    card?.scrollIntoView({ behavior: "smooth", block: "start" });
    card?.focus({ preventScroll: true });
  }
  function nextUnresolved() {
    const index = data.rows.findIndex(row => row.source.iri === lastJumped.current);
    const next = [...data.rows.slice(index + 1), ...data.rows.slice(0, index + 1)]
      .find(row => !isDecisionComplete(decisions[row.source.iri]));
    if (next) jump(next.source.iri);
  }
  return <section aria-label={t("modelMerge.decisions")} className="space-y-4">
    <OntologyReviewSnippetViewer data={data} decisions={decisions} t={t} onSelectSourceEntity={jump} onOpenEntity={onOpenEntity} />
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h3>{t("ontologyReview.merge.title")}</h3>
      <p role="status">{t("ontologyReview.merge.openDecisions", { count: unresolved.length })}</p>
      {unresolved.length > 0 && <AppButton disabled={disabled} onClick={nextUnresolved}>
        {t("ontologyReview.merge.jumpToNextUnresolved")}
      </AppButton>}
    </div>
    {data.rows.length === 0 && <p>{t("modelReview.noMatches")}</p>}
    {conflicts.length > 0 && <section aria-label={t("ontologyReview.merge.conflictsTitle")}>
      <h4>{t("ontologyReview.merge.conflictsTitle")}</h4>
      {conflicts.map(conflict => <article key={conflict.conflict_id} className="app-card-muted space-y-2 p-3">
        <p>{conflict.kind}: {conflict.message}</p>
        {conflict.blocking && <strong>{t("ontologyReview.merge.blocking")}</strong>}
        <p className="break-all">{conflict.unresolved_iri}</p>
        {conflict.affected_triples.map((triple, index) => <pre key={index} className="overflow-auto whitespace-pre-wrap">
          {`${triple.subject} ${triple.predicate} ${triple.object}`}
        </pre>)}
        <ul>{conflict.resolution_options.map(option => <li key={option}>{option}</li>)}</ul>
      </article>)}
    </section>}
    {data.rows.map(row => <div key={row.source.iri} tabIndex={-1}
      aria-label={row.source.label} ref={element => { cards.current[row.source.iri] = element; }}>
      <OntologyMergeEntityCard row={row} decision={decisions[row.source.iri]} targetDocuments={data.target_documents}
        disabled={disabled} t={t} onDecisionChange={decision => onDecisionChange(row.source.iri, decision)} />
    </div>)}
    <AppButton variant="primary" disabled={disabled || submitting || !areAllDecisionsComplete(data.rows, decisions)}
      onClick={onPrepareMerge}>{t(submitting ? "modelMerge.previewing" : "modelMerge.preview")}</AppButton>
  </section>;
}
