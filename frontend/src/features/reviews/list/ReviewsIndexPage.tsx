import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { getInbox } from "../../../api/content/reviewCollaborationApi";
import type { ReviewListEntry } from "../../../api/content/reviewDecoders";
import { listReviews, type ReviewListView } from "../../../api/content/reviewsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useProjects } from "../../../projects/projectContext";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { classNames } from "../../../ui/styles/classNames";
import { readableChangeSetTitle } from "../../changeSets/changeSetTitle";
import { useMemberNames } from "../../threads/data/useMemberNames";
import ImportProposalList from "../../importProposals/ImportProposalList";
import InboxView from "../inbox/InboxView";
import ReviewStateBadge from "./ReviewStateBadge";

type IndexView = "for_me" | "open" | "merged";

const VIEWS: readonly IndexView[] = ["for_me", "open", "merged"];

/**
 * `/reviews`: the user's inbox by default (curation-ui.md CU-10: waiting for me, sent back
 * to me, my open proposals, recently merged), every open change set, and the merged ones.
 */
export default function ReviewsIndexPage() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  const [view, setView] = useState<IndexView>("for_me");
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
          {view === "for_me" ? <Inbox projectId={projectId} /> : <ReviewList projectId={projectId} view={view} />}
          <ImportProposalList projectId={projectId} state={view === "merged" ? "merged" : "open"} />
        </>
      )}
    </div>
  );
}

function Inbox({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => getInbox(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  return <InboxView projectId={projectId} inbox={state.value} />;
}

function ReviewList({ projectId, view }: { projectId: string; view: ReviewListView }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listReviews(projectId, view, signal), [projectId, view]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  if (state.value.length === 0) {
    return <p className="app-text-muted text-sm">{t(`reviews.index.empty.${view}`)}</p>;
  }
  return (
    <ul className="space-y-2">
      {state.value.map((entry) => (
        <ReviewRow key={entry.changeSet.changeSetId} entry={entry} />
      ))}
    </ul>
  );
}

function ReviewRow({ entry }: { entry: ReviewListEntry }) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(entry.changeSet.projectId);
  const counts = entry.conflictCounts;
  const proposer = entry.changeSet.openedBy === people.currentUserId ? t("reviews.you") : people.nameOf(entry.changeSet.openedBy);
  const meta = [
    proposer,
    formatTimeAgo(entry.changeSet.openedAt, i18n.resolvedLanguage),
    t("reviews.index.items", { count: entry.touchedCount }),
    ...(entry.uncoveredCount > 0 ? [t("reviews.summary.approvalsMissing", { count: entry.uncoveredCount })] : []),
  ];
  return (
    <li>
      <Link to={appPaths.review(entry.changeSet.changeSetId)} className="app-card block space-y-1 p-3 hover:shadow">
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
