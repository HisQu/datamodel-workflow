import { useId } from "react";
import { useTranslation } from "react-i18next";
import type { CandidateListing } from "../../../api/content/curationApi";
import { keepNewTerms } from "../../../api/content/reviewCollaborationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { useReviewTermNames } from "../conflicts/conflictTermNames";
import ConfirmChecklist from "../../../ui/forms/ConfirmChecklist";
import { bulkKeepableCandidates } from "./bulkSelection";

/**
 * Bulk decisions on possible duplicates, only where safe (curation-ui.md CU-9): keep the new
 * terms whose possible duplicates scored low. It shows the exact list, which can be narrowed,
 * before it runs; the server writes one resolution per term. Marking the changed terms as
 * reviewed all at once is the review lead's (`ReviewLead`), beside the list it counts.
 */
export default function BulkDecisions({
  review,
  candidates,
  canEdit,
  onChanged,
}: {
  review: Review;
  candidates: CandidateListing | null;
  canEdit: boolean;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const headingId = useId();
  const names = useReviewTermNames(review);
  // As the outline names a term (P-E): the review's names in the reader's language first, then the candidate summary's
  // label (English or untagged, from the server), then that it has none, never its IRI's end (P-F).
  const termName = (iri: string, summaryLabel: string | null | undefined) =>
    names[iri] ?? summaryLabel ?? t("reviews.unnamedTerm");
  const keepable =
    canEdit && candidates !== null ? bulkKeepableCandidates(candidates.candidates, candidates.bulkKeepThreshold) : [];
  // Nothing safe to decide in bulk says nothing (Johannes, 14 Dec 14:22: an element only saying something is absent goes).
  if (keepable.length === 0 || candidates === null) {
    return null;
  }
  return (
    <section className="space-y-2" aria-labelledby={headingId}>
      <h4 id={headingId} className="app-subsection-title text-sm">
        {t("reviews.collaboration.bulk.title")}
      </h4>
      <ConfirmChecklist
        key={`keep:${keepable.map((view) => view.candidate.candidateId).join("|")}`}
        options={keepable.map((view) => ({
          id: view.candidate.candidateId,
          label: t("reviews.collaboration.bulk.keepRow", {
            term: termName(view.candidate.term, view.termSummary?.label),
            target: termName(view.candidate.target, view.targetSummary?.label),
            score: view.candidate.scores.total.toFixed(2),
          }),
        }))}
        offer={(count) => t("reviews.collaboration.bulk.keepOffer", { count, threshold: candidates.bulkKeepThreshold })}
        confirm={(count) => t("reviews.collaboration.bulk.keepConfirm", { count })}
        reasonLabel={t("reviews.collaboration.bulk.reason")}
        run={async (ids, reason) => {
          await keepNewTerms(review.changeSet.changeSetId, review.head, ids, reason);
          onChanged();
        }}
      />
    </section>
  );
}
