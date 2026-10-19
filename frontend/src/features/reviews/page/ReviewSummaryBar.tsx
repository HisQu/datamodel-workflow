import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { blockingCount, openItemIds, type ReviewPageState } from "../state/reviewPageState";

/**
 * The counters v1's merge review had (UX-25): what blocks a silent merge, which items still
 * need a look, which approvals are missing; and "next open item".
 */
export default function ReviewSummaryBar({
  review,
  state,
  onNextOpen,
}: {
  review: Review;
  state: ReviewPageState;
  onNextOpen: () => void;
}) {
  const { t } = useTranslation();
  const blocking = blockingCount(review);
  const open = openItemIds(review, state).length;
  const counts = review.conflictCheck?.counts ?? null;
  const closedState = review.changeSet.state;
  if (closedState === "merged" || closedState === "scrapped") {
    return (
      <div className="app-card p-3 text-sm" role="status">
        {t(`reviews.summary.closed.${closedState}`)}
      </div>
    );
  }
  return (
    <div className="app-card flex flex-wrap items-center gap-3 p-3 text-sm" role="status">
      <span className={classNames("font-semibold", blocking > 0 ? "app-status-text-error" : "app-status-text-success")}>
        {blocking > 0 ? t("reviews.summary.blocking", { count: blocking }) : t("reviews.summary.nothingBlocking")}
      </span>
      {counts !== null ? (
        <span className="app-text-muted">
          {t("reviews.summary.levels", { conflict: counts.conflict, check: counts.check, info: counts.info })}
        </span>
      ) : (
        <span className="app-text-muted">{t("reviews.summary.notConflictChecked")}</span>
      )}
      <span className="app-text-muted">{t("reviews.summary.approvalsMissing", { count: review.summary.uncovered.length })}</span>
      <span className="flex-1" />
      <span className="app-text-muted">{t("reviews.summary.openItems", { count: open })}</span>
      <AppButton size="sm" variant="secondary" disabled={open === 0} onClick={onNextOpen}>
        {t("reviews.summary.nextOpen")}
      </AppButton>
    </div>
  );
}
