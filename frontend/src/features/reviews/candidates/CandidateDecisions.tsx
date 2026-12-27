import { useId } from "react";
import { useTranslation } from "react-i18next";
import type { CandidateView, TermSummary } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { useTermCardsByCommit } from "../../ontology";
import { labelIn, useReviewTermNames } from "../conflicts/conflictTermNames";
import { candidateTermName, distinctNames } from "./candidateModel";
import ResolvedCandidate from "./ResolvedCandidate";

/**
 * The possible duplicates people decided on the change set, each led by the term it is about and shown as its term's
 * unit shows it (#242). A term a later change dropped is gone at the head, so it is named as it was where it was
 * decided, or for a dismissal, which records no head, where the proposal was found.
 */
export default function CandidateDecisions({ review, views }: { review: Review; views: readonly CandidateView[] }) {
  const { t, i18n } = useTranslation();
  const headingId = useId();
  const language = i18n.resolvedLanguage ?? "en";
  const labels = useReviewTermNames(review);
  const decidedAt = useTermCardsByCommit(review.changeSet.projectId, views.map(namedAt));
  if (views.length === 0) return null;
  const nameOf = (iri: string, summary: TermSummary | null, view: CandidateView) => {
    const asDecided = labelIn(decidedAt.get(namedAt(view))?.get(iri)?.labels ?? [], language);
    return candidateTermName(iri, summary, labels) ?? asDecided ?? t("reviews.unnamedTerm");
  };
  return (
    <section className="space-y-1" aria-labelledby={headingId}>
      <h4 id={headingId} className="app-subsection-title text-sm">
        {t("reviews.curation.candidates.title", { count: views.length })}
      </h4>
      {views.map((view) => {
        const names = distinctNames(
          { iri: view.candidate.term, name: nameOf(view.candidate.term, view.termSummary, view) },
          { iri: view.candidate.target, name: nameOf(view.candidate.target, view.targetSummary, view) },
        );
        return (
          <ResolvedCandidate
            key={view.candidate.candidateId}
            view={view}
            termName={names.term}
            targetName={names.target}
            labels={labels}
            projectId={review.changeSet.projectId}
          />
        );
      })}
    </section>
  );
}

/** The version a decided proposal's names are read at: where it was resolved, or else where it was found. */
function namedAt(view: CandidateView): string {
  return view.candidate.resolution?.resolvedHead ?? view.candidate.foundAtHead;
}
