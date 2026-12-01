import { useId } from "react";
import { useTranslation } from "react-i18next";
import type { CandidateView, TermSummary } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { useTermCardsByCommit } from "../../ontology";
import { labelIn, useReviewTermNames } from "../conflicts/conflictTermNames";
import { candidateTermName } from "./candidateModel";
import ResolvedCandidate from "./ResolvedCandidate";

/**
 * The possible duplicates decided on the change set, each led by the term it is about and shown as its term's unit
 * shows it (#242). A term that its resolution dropped is gone at the head, so it is named at the version its proposal
 * was found at.
 */
export default function CandidateDecisions({ review, views }: { review: Review; views: readonly CandidateView[] }) {
  const { t, i18n } = useTranslation();
  const headingId = useId();
  const language = i18n.resolvedLanguage ?? "en";
  const labels = useReviewTermNames(review);
  const foundAt = useTermCardsByCommit(review.changeSet.projectId, views.map((view) => view.candidate.foundAtHead));
  if (views.length === 0) return null;
  const nameOf = (iri: string, summary: TermSummary | null, found: string) =>
    candidateTermName(iri, summary, labels) ?? labelIn(foundAt.get(found)?.get(iri)?.labels ?? [], language) ?? t("reviews.unnamedTerm");
  return (
    <section className="space-y-1" aria-labelledby={headingId}>
      <h4 id={headingId} className="app-subsection-title text-sm">{t("reviews.curation.candidates.title", { count: views.length })}</h4>
      {views.map((view) => (
        <ResolvedCandidate
          key={view.candidate.candidateId}
          view={view}
          termName={nameOf(view.candidate.term, view.termSummary, view.candidate.foundAtHead)}
          targetName={nameOf(view.candidate.target, view.targetSummary, view.candidate.foundAtHead)}
          labels={labels}
          projectId={review.changeSet.projectId}
        />
      ))}
    </section>
  );
}
