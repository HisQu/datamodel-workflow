import { WorkspaceLink } from "../../../shell/workspace";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { parseThreadEntryRef } from "../../../shared/references/threadReferences";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import CopyReference from "../../../ui/content/CopyReference";
import { useProjects } from "../../../projects/projectContext";
import { readableChangeSetTitle } from "../../changeSets/changeSetTitle";
import { useMemberNames } from "../../../projects/members/useMemberNames";
import ReviewStateBadge from "../list/ReviewStateBadge";
import { allows } from "../state/decisionRules";

/**
 * Title, state, who proposed it when, and the Thread entries it was saved from. `compact` in
 * a Thread's current step, whose header already names the step.
 */
export default function ReviewHeader({ review, compact = false }: { review: Review; compact?: boolean }) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(review.changeSet.projectId);
  const changeSet = review.changeSet;
  const time = formatTimeAgo(changeSet.openedAt, i18n.resolvedLanguage);
  // What merges where (IM-THREAD, the final review's content): the project it merges into, by its name, never an id.
  const { projects } = useProjects();
  const projectName =
    projects.status === "loaded"
      ? (projects.value.find((project) => project.projectId === changeSet.projectId)?.name ?? null)
      : null;
  const destination =
    projectName === null || changeSet.state === "scrapped"
      ? null
      : t(changeSet.state === "merged" ? "reviews.page.mergedInto" : "reviews.page.mergesInto", {
          project: projectName,
        });
  return (
    <header className="space-y-1">
      <div className="flex flex-wrap items-start gap-2">
        {compact ? (
          <h4 className="app-title flex-1 text-sm font-semibold">{readableChangeSetTitle(changeSet.title)}</h4>
        ) : (
          <h2 className="app-title flex-1 text-xl font-bold">{readableChangeSetTitle(changeSet.title)}</h2>
        )}
        <ReviewStateBadge state={changeSet.state} mergeable={allows(review, "merge")} />
      </div>
      <p className="app-text-muted flex flex-wrap items-center gap-x-1 text-sm">
        {changeSet.openedBy === people.currentUserId
          ? t("reviews.page.proposedByYou", { time })
          : t("reviews.page.proposed", { name: review.proposerName ?? people.nameOf(changeSet.openedBy), time })}
        <CopyReference value={review.head} label={t("reviews.page.copyHead")} />
      </p>
      {destination === null ? null : <p className="app-text-muted text-sm">{destination}</p>}
      {changeSet.originThreadEntries.length > 0 ? (
        <p className="app-text-muted text-sm">
          {t("reviews.page.savedFrom")}{" "}
          {changeSet.originThreadEntries.map((reference) => {
            const entry = parseThreadEntryRef(reference);
            return entry === null ? null : (
              <WorkspaceLink
                key={reference}
                route={appPaths.thread(entry.threadId, entry.number)}
                className="app-link mr-2 underline"
              >
                {t("reviews.page.threadEntry", { number: entry.number })}
              </WorkspaceLink>
            );
          })}
        </p>
      ) : null}
    </header>
  );
}
