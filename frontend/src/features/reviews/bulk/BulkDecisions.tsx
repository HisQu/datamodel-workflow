import { useId } from "react";
import { useTranslation } from "react-i18next";
import type { CandidateListing } from "../../../api/content/curationApi";
import { keepNewTerms, markUnitsOk } from "../../../api/content/reviewCollaborationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { useReviewTermNames } from "../conflicts/conflictTermNames";
import type { OutlineRow } from "../outline/reviewOutline";
import ConfirmChecklist from "../../../ui/forms/ConfirmChecklist";
import { bulkKeepableCandidates, bulkMarkableRows } from "./bulkSelection";

/**
 * Bulk decisions, only where safe (curation-ui.md CU-9): mark OK the units I curate that
 * have nothing open about them, and keep the new terms whose possible duplicates scored
 * low. Each shows the exact list, which can be narrowed, before it runs; the server writes
 * one mark or one resolution per unit. Everything else is decided one unit at a time.
 */
export default function BulkDecisions({
  review,
  rows,
  candidates,
  canMark,
  canEdit,
  onChanged,
}: {
  review: Review;
  rows: readonly OutlineRow[];
  candidates: CandidateListing | null;
  canMark: boolean;
  canEdit: boolean;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const headingId = useId();
  const names = useReviewTermNames(review);
  // As the outline names a term (P-E): the review's names in the reader's language first, then the candidate summary's
  // label (English or untagged, from the server), then that it has none, never its IRI's end (P-F).
  const termName = (iri: string, summaryLabel: string | null | undefined) => names[iri] ?? summaryLabel ?? t("reviews.unnamedTerm");
  const markable = canMark ? bulkMarkableRows(rows, review) : [];
  const keepable = canEdit && candidates !== null ? bulkKeepableCandidates(candidates.candidates, candidates.bulkKeepThreshold) : [];
  if (!canMark && !canEdit) {
    return null;
  }
  return (
    <section className="space-y-2" aria-labelledby={headingId}>
      <h4 id={headingId} className="app-subsection-title text-sm">
        {t("reviews.collaboration.bulk.title")}
      </h4>
      {markable.length === 0 && keepable.length === 0 ? <p className="app-text-muted text-sm">{t("reviews.collaboration.bulk.nothing")}</p> : null}
      {markable.length > 0 ? (
        <ConfirmChecklist
          key={`marks:${markable.map((row) => row.key).join("|")}`}
          options={markable.map((row) => ({ id: row.key, label: row.name }))}
          offer={(count) => t("reviews.collaboration.bulk.markOffer", { count })}
          confirm={(count) => t("reviews.collaboration.bulk.markConfirm", { count })}
          reasonLabel={null}
          run={async (ids) => {
            await markUnitsOk(review.changeSet.changeSetId, review.head, ids);
            onChanged();
          }}
        />
      ) : null}
      {keepable.length > 0 && candidates !== null ? (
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
      ) : null}
    </section>
  );
}
