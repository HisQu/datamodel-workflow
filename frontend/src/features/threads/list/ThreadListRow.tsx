import { ArrowsRightLeftIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../app/appPaths";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { classNames } from "../../../ui/styles/classNames";
import { useThreadRowFacts } from "../data/useThreadRowFacts";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import ThreadSubjectLink from "../page/ThreadSubjectLink";

interface ThreadListRowProps {
  summary: ThreadSummary;
  hostName: string;
  selected: boolean;
}

/** One Thread in the sidebar, T3 Code-style: title, status, host, last activity, unread. */
export default function ThreadListRow({ summary, hostName, selected }: ThreadListRowProps) {
  const { t, i18n } = useTranslation();
  const facts = useThreadRowFacts(summary);
  const unread = facts.unread && !selected;

  return (
    <li>
      <Link
        to={appPaths.thread(summary.threadId)}
        className={classNames("app-nav-item block space-y-1 px-2.5 py-2 text-sm", selected && "app-nav-item-active")}
        aria-current={selected ? "page" : undefined}
      >
        <span className="flex items-center gap-1.5">
          <span
            className={classNames("h-2 w-2 shrink-0 rounded-full", unread ? "bg-[var(--app-accent)]" : "bg-transparent")}
            aria-hidden="true"
          />
          {unread ? <span className="sr-only">{t("threads.list.unread")}</span> : null}
          <span className={classNames("min-w-0 flex-1 truncate", unread ? "font-semibold" : "font-medium")} title={summary.title}>
            {summary.title}
          </span>
          <ThreadStatusBadge status={facts.status} compact={true} />
        </span>
        <span className="app-text-muted flex items-center gap-1.5 pl-3.5 text-[11px]">
          {summary.parent === null ? null : (
            <ArrowsRightLeftIcon className="h-3 w-3 shrink-0" aria-label={t("threads.list.fork")} />
          )}
          <span className="min-w-0 truncate">{hostName}</span>
          <span aria-hidden="true">·</span>
          <time dateTime={facts.lastActivityAt} title={formatDateTime(facts.lastActivityAt, i18n.resolvedLanguage)} className="shrink-0">
            {formatTimeAgo(facts.lastActivityAt, i18n.resolvedLanguage)}
          </time>
        </span>
        {summary.subject == null ? null : <ThreadSubjectLink subject={summary.subject} link={false} />}
      </Link>
    </li>
  );
}
