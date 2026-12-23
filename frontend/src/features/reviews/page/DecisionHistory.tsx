import { useId } from "react";
import { useTranslation } from "react-i18next";
import type { CandidateListing } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import CandidateDecisions from "../candidates/CandidateDecisions";
import { decidedByPerson } from "../candidates/candidateModel";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useMemberNames } from "../../../projects/members/useMemberNames";
import ConfirmedVersions from "../../versions/merge/ConfirmedVersions";
import { changedItemName, mergeApprovalText } from "./decisionLabels";
import HistoricalDecisions from "./HistoricalDecisions";

/**
 * The decisions taken on the change set, newest first, those on an earlier head greyed; then each possible duplicate
 * a person decided on it (#242). `candidates`: the review's proposals, `null` while they load. Nothing decided yet shows
 * nothing (Johannes, 14 Dec 14:22: "No curator has decided yet" told the reviewer nothing to act on).
 */
export default function DecisionHistory({
  review,
  candidates,
}: {
  review: Review;
  candidates: CandidateListing | null;
}) {
  const { t, i18n } = useTranslation();
  const headingId = useId();
  const people = useMemberNames(review.changeSet.projectId);
  const decidedCandidates = (candidates?.candidates ?? []).filter(decidedByPerson);
  if (review.decisions.length === 0 && decidedCandidates.length === 0 && !review.historicalReview) {
    return null;
  }
  return (
    <section className="app-card space-y-2 p-3" aria-labelledby={headingId}>
      <h3 id={headingId} className="app-title text-base font-semibold">
        {t("reviews.decisions.title")}
      </h3>
      <ul className="space-y-1 text-sm">
        {review.decisions.map((decision) => (
          <li key={decision.decisionId} className={decision.outdated ? "app-text-muted" : ""}>
            <span className="font-semibold">{t(`reviews.decisions.kinds.${decision.kind}`)}</span>{" "}
            {decision.reviewer === people.currentUserId
              ? t("reviews.decisions.byYou", { time: formatTimeAgo(decision.at, i18n.resolvedLanguage) })
              : t("reviews.decisions.by", {
                  name: people.nameOf(decision.reviewer),
                  time: formatTimeAgo(decision.at, i18n.resolvedLanguage),
                })}
            {decision.outdated ? `, ${t("reviews.decisions.outdated")}` : ""}
            {decision.mergeApprovers !== null && decision.mergeApprovers.length > 0
              ? `, ${mergeApprovalText(decision.mergeApprovers, people.nameOf, t, i18n.resolvedLanguage)}`
              : ""}
            {decision.comment !== "" ? <span>: {decision.comment}</span> : null}
            {decision.acknowledgementNote !== null ? (
              <span className="app-text-muted">
                {" "}
                ({t("reviews.decisions.acknowledged", { note: decision.acknowledgementNote })})
              </span>
            ) : null}
            <ConfirmedVersions decision={decision} nameOf={(itemId) => changedItemName(review, itemId)} />
          </li>
        ))}
      </ul>
      <CandidateDecisions review={review} views={decidedCandidates} />
      {review.historicalReview ? <HistoricalDecisions history={review.historicalReview} /> : null}
    </section>
  );
}
