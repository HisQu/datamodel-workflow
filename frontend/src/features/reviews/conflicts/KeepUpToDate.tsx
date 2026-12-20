import { useTranslation } from "react-i18next";
import type { MaintainOffer } from "../../../api/content/conflictCheckDecoders";
import type { Review } from "../../../api/content/reviewDecoders";
import { keepUpToDate } from "../../../api/threads/maintainedRebuildsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { allows } from "../state/decisionRules";

/**
 * The offer beside an artifact the change leaves out of date that a tool step builds (ADR-0044; IM-THREAD, 3 Nov
 * 09:42: tool-built parts rebuild with the ontology change, in the same change set): one click keeps it up to date
 * from now on, and its rebuild joins this change set. Where that step can't, it says why (P-B).
 */
export default function KeepUpToDate({
  review,
  offer,
  onChanged,
}: {
  review: Review;
  offer: MaintainOffer;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const keep = useSubmission();
  if (offer.problem !== null) {
    return (
      <p className="app-text-muted text-xs">{t("reviews.conflicts.cannotKeepUpToDate", { problem: offer.problem })}</p>
    );
  }
  if (!allows(review, "edit")) return null;
  return (
    <div className="space-y-1">
      <AppButton
        size="xs"
        variant="secondary"
        disabled={keep.state.status === "submitting"}
        onClick={() => {
          keep.submit(async () => {
            await keepUpToDate(review.changeSet.changeSetId, offer.itemId, review.head);
            onChanged();
          });
        }}
      >
        {t("reviews.conflicts.keepUpToDate")}
      </AppButton>
      <p className="app-text-muted text-xs">{t("reviews.conflicts.keepUpToDateExplained")}</p>
      {keep.state.status === "failed" ? <ErrorNotice error={keep.state.error} compact={true} /> : null}
    </div>
  );
}
