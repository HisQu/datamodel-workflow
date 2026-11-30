import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getCandidates, type TermSummary } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import { useReviewTermNames } from "../conflicts/conflictTermNames";
import { candidateTermName } from "./candidateModel";
import ResolvedCandidate from "./ResolvedCandidate";

/**
 * The possible duplicates a person resolved on a decided change set, each under its term (#242; IM-THREAD): how,
 * by whom, what the commit rewrote and what it dropped, read-only, as the review shows it beside the term. Module B
 * keeps them with the change set (`candidates.py`); none resolved, nothing shows.
 */
export default function ResolvedDuplicates({ review }: { review: Review }) {
  const { t } = useTranslation();
  const labels = useReviewTermNames(review);
  const { changeSetId, projectId } = review.changeSet;
  const load = useCallback((signal: AbortSignal) => getCandidates(changeSetId, signal), [changeSetId]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  // A person's decisions only: module B also closes a proposal itself when its term or target is gone (no actor).
  const resolved = state.value.candidates.filter((view) => view.candidate.state !== "open" && (view.candidate.history.at(-1)?.actor ?? null) !== null);
  if (resolved.length === 0) return null;
  const named = (iri: string, summary: TermSummary | null) => candidateTermName(iri, summary, labels) ?? t("reviews.unnamedTerm");
  return (
    <Section title={t("reviews.curation.candidates.title", { count: resolved.length })}>
      <ul className="space-y-2">
        {resolved.map((view) => (
          <li key={view.candidate.candidateId} className="space-y-1">
            <p className="text-sm font-semibold">{named(view.candidate.term, view.termSummary)}</p>
            <ResolvedCandidate view={view} targetName={named(view.candidate.target, view.targetSummary)} labels={labels} projectId={projectId} />
          </li>
        ))}
      </ul>
    </Section>
  );
}
