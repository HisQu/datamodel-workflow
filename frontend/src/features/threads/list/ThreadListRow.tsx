import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { classNames } from "../../../ui/styles/classNames";
import { useThreadRowFacts } from "../data/useThreadRowFacts";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import ThreadSubjectLink from "../page/ThreadSubjectLink";
import ThreadRowMeta from "./ThreadRowMeta";

interface ThreadListRowProps {
  summary: ThreadSummary;
  /** `null` when the viewer hosts the Thread. */
  hostName: string | null;
  selected: boolean;
}

/**
 * One Thread in the sidebar: the title has the row's full width and wraps to two lines;
 * below it one line holds the status, the subject and, at the right, the last activity.
 */
export default function ThreadListRow({ summary, hostName, selected }: ThreadListRowProps) {
  const { t } = useTranslation();
  const facts = useThreadRowFacts(summary);
  const unread = facts.unread && !selected;

  return (
    <li>
      <Link
        to={appPaths.thread(summary.threadId)}
        className={classNames("app-nav-item block space-y-0.5 px-2 py-1.5 text-sm", selected && "app-nav-item-active")}
        aria-current={selected ? "page" : undefined}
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
          <ThreadStatusBadge status={facts.status} compact={true} />
          {summary.subject == null ? null : (
            <span className="min-w-0 flex-1 basis-10">
              <ThreadSubjectLink subject={summary.subject} link={false} />
            </span>
          )}
          <ThreadRowMeta hostName={hostName} lastActivityAt={facts.lastActivityAt} fork={summary.parent !== null} className="ml-auto max-w-full" />
        </span>
      </Link>
    </li>
  );
}
