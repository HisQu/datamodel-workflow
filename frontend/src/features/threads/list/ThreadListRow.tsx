import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { PersonPlacementEvent } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { appPaths } from "../../../shared/routing/appPaths";
import Chip from "../../../ui/feedback/Chip";
import { classNames } from "../../../ui/styles/classNames";
import { useThreadRowFacts } from "../data/useThreadRowFacts";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import ThreadSubjectLink from "../page/ThreadSubjectLink";
import type { InboxPlace } from "./inboxPlacement";
import ThreadRowActions from "./ThreadRowActions";
import ThreadRowMeta from "./ThreadRowMeta";

interface ThreadListRowProps {
  summary: ThreadSummary;
  /** `null` when the viewer hosts the Thread. */
  hostName: string | null;
  selected: boolean;
  /** Where the Thread sits in the viewer's list (F44). */
  place: InboxPlace;
  /** ISO 8601, while snoozed: when it wakes. */
  snoozedUntil: string | null;
  /** Pinned by the viewer. */
  pinned: boolean;
  onPlace: (event: PersonPlacementEvent, snoozedUntil?: Date) => void;
}

/**
 * One Thread in the sidebar: the title has the row's full width and wraps to two lines;
 * below it one line holds the status, the subject and, at the right, the last activity.
 * Settle and snooze show over the row's corner on hover or focus (F44, as in T3 Code); a
 * woken Thread carries "Woke" until it is opened.
 */
export default function ThreadListRow({ summary, hostName, selected, place, snoozedUntil, pinned, onPlace }: ThreadListRowProps) {
  const { t, i18n } = useTranslation();
  const facts = useThreadRowFacts(summary);
  const unread = facts.unread && !selected;
  const woke = place === "woke";

  return (
    <li className="group relative">
      <Link
        to={appPaths.thread(summary.threadId)}
        className={classNames("app-nav-item block space-y-0.5 px-2 py-1.5 text-sm", selected && "app-nav-item-active")}
        aria-current={selected ? "page" : undefined}
        onClick={woke ? () => { onPlace("wake"); } : undefined}
      >
        <span className="flex items-start gap-1.5">
          <span
            className={classNames("mt-1.5 h-2 w-2 shrink-0 rounded-full", unread ? "bg-[var(--app-accent)]" : "bg-transparent")}
            aria-hidden="true"
          />
          {unread ? <span className="sr-only">{t("threads.list.unread")}</span> : null}
          <span className={classNames("line-clamp-2 min-w-0 flex-1 break-words leading-snug", unread ? "font-semibold" : "font-medium")} title={summary.title}>
            {summary.title}
          </span>
        </span>
        {/* The subject gives way down to a few characters; where even that does not fit, the
            time and host move below, still at the right. */}
        <span className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5 pl-3.5">
          {woke ? (
            <Chip tone="warning" size="compact" title={t("threads.list.placement.wokeTitle")}>{t("threads.list.placement.woke")}</Chip>
          ) : null}
          <ThreadStatusBadge status={facts.status} compact={true} />
          {place === "snoozed" && snoozedUntil !== null ? (
            <span className="app-text-muted text-xs">{t("threads.list.placement.snoozedUntil", { time: formatDateTime(snoozedUntil, i18n.resolvedLanguage) })}</span>
          ) : null}
          {summary.subject == null ? null : (
            <span className="min-w-0 flex-1 basis-10">
              <ThreadSubjectLink subject={summary.subject} link={false} />
            </span>
          )}
          <ThreadRowMeta hostName={hostName} lastActivityAt={facts.lastActivityAt} fork={summary.parent !== null} className="ml-auto max-w-full" />
        </span>
      </Link>
      {/* Above the rows below it. */}
      <span className="app-surface absolute right-1 top-1 z-10 flex items-center gap-0.5 rounded opacity-0 shadow-sm transition-opacity focus-within:opacity-100 group-hover:opacity-100">
        <ThreadRowActions
          title={summary.title}
          place={place}
          pinned={pinned}
          canSettleOrSnooze={summary.canSettleOrSnooze}
          onPlace={onPlace}
        />
      </span>
    </li>
  );
}
