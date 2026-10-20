import { useCallback, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ReviewListEntry } from "../../../api/content/reviewDecoders";
import { listReviews, type ReviewListView } from "../../../api/content/reviewsApi";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useProjects } from "../../../projects/projectContext";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { classNames } from "../../../ui/styles/classNames";
import { readableChangeSetTitle } from "../../changeSets/changeSetTitle";
import { useMemberNames } from "../../threads/data/useMemberNames";
import ImportProposalList from "../../importProposals/ImportProposalList";
import ReviewStateBadge from "./ReviewStateBadge";

const VIEWS: readonly ReviewListView[] = ["open", "to_review", "merged"];

/** `/reviews`: open change sets, those waiting for the user's decision, recently merged. */
export default function ReviewsIndexPage() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  const [view, setView] = useState<ReviewListView>("open");
  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <h2 className="app-title text-xl font-bold">{t("sections.reviews")}</h2>
      <p className="app-text-muted max-w-2xl text-sm">{t("reviews.index.intro")}</p>
      <div className="flex gap-2" role="tablist">
        {VIEWS.map((candidate) => (
          <button
            key={candidate}
            type="button"
            role="tab"
            aria-selected={candidate === view}
            className={classNames("app-page-switcher-button rounded px-3 py-1 text-sm", candidate === view ? "app-nav-item-active" : "")}
            onClick={() => {
              setView(candidate);
            }}
          >
            {t(`reviews.index.views.${candidate}`)}
          </button>
        ))}
      </div>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
      ) : (
        <>
          <ReviewList
            projectId={projectId}
            view={view}
            emptyAction={
              view === "to_review" ? (
                <button
                  type="button"
                  className="app-link underline"
                  onClick={() => {
                    setView("open");
                  }}
                >
                  {t("reviews.index.seeOpen")}
                </button>
              ) : null
            }
          />
          <ImportProposalList projectId={projectId} state={view === "merged" ? "merged" : "open"} />
        </>
      )}
    </div>
  );
}

export function ReviewList({
  projectId,
  view,
  compact = false,
  emptyAction = null,
}: {
  projectId: string;
  view: ReviewListView;
  compact?: boolean;
  /** What to offer when the list is empty, after the empty text. */
  emptyAction?: ReactNode;
}) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listReviews(projectId, view, signal), [projectId, view]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={compact} />;
  }
  if (state.value.length === 0) {
    return (
      <p className={classNames("app-text-muted text-sm", compact ? "px-4 py-3" : "")}>
        {t(`reviews.index.empty.${view}`)} {emptyAction}
      </p>
    );
  }
  return (
    <ul className={compact ? "space-y-1 px-2 py-2" : "space-y-2"}>
      {state.value.map((entry) => (
        <ReviewRow key={entry.changeSet.changeSetId} entry={entry} compact={compact} />
      ))}
    </ul>
  );
}

function ReviewRow({ entry, compact }: { entry: ReviewListEntry; compact: boolean }) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(entry.changeSet.projectId);
  const counts = entry.conflictCounts;
  const proposer = entry.changeSet.openedBy === people.currentUserId ? t("reviews.you") : people.nameOf(entry.changeSet.openedBy);
  const meta = [
    ...(compact ? [] : [proposer]),
    formatTimeAgo(entry.changeSet.openedAt, i18n.resolvedLanguage),
    t("reviews.index.items", { count: entry.touchedCount }),
    ...(!compact && entry.uncoveredCount > 0 ? [t("reviews.summary.approvalsMissing", { count: entry.uncoveredCount })] : []),
  ];
  return (
    <li>
      <Link to={appPaths.review(entry.changeSet.changeSetId)} className={classNames("app-card block space-y-1 hover:shadow", compact ? "p-2" : "p-3")}>
        <span className="flex items-start gap-2">
          <span className="app-title min-w-0 flex-1 text-sm font-semibold">{readableChangeSetTitle(entry.changeSet.title)}</span>
          <ReviewStateBadge state={entry.changeSet.state} />
        </span>
        <span className="app-text-muted flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
          <span className="inline-block first-letter:uppercase">{meta.join(", ")}</span>
          {counts !== null && counts.conflict > 0 ? (
            <span className="app-chip app-chip-danger px-1.5 py-0.5">{t("reviews.index.conflicts", { count: counts.conflict })}</span>
          ) : null}
          {entry.callerCanDecide && !entry.callerApprovedHead && entry.changeSet.state === "open" ? (
            <span className="app-chip app-chip-info px-1.5 py-0.5">{t("reviews.index.yourTurn")}</span>
          ) : null}
        </span>
      </Link>
    </li>
  );
}
