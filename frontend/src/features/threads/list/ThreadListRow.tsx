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
 * One Thread in the sidebar, T3 Code-style: title, status, host, last activity, unread.
 * The title wraps to two lines, so long (German) titles stay readable beside the status.
 */
export default function ThreadListRow({ summary, hostName, selected }: ThreadListRowProps) {
  const { t } = useTranslation();
  const facts = useThreadRowFacts(summary);
  const unread = facts.unread && !selected;

  return (
    <li>
      <Link
        to={appPaths.thread(summary.threadId)}
        className={classNames("app-nav-item block space-y-1 px-2.5 py-2 text-sm", selected && "app-nav-item-active")}
        aria-current={selected ? "page" : undefined}
      >
        <span className="flex items-start gap-1.5">
          <span
            className={classNames("mt-1.5 h-2 w-2 shrink-0 rounded-full", unread ? "bg-[var(--app-accent)]" : "bg-transparent")}
            aria-hidden="true"
          />
          {unread ? <span className="sr-only">{t("threads.list.unread")}</span> : null}
          <span className={classNames("line-clamp-2 min-w-0 flex-1 break-words", unread ? "font-semibold" : "font-medium")} title={summary.title}>
            {summary.title}
          </span>
          <ThreadStatusBadge status={facts.status} compact={true} className="mt-0.5" />
        </span>
        <span className="block pl-3.5">
          <ThreadRowMeta hostName={hostName} lastActivityAt={facts.lastActivityAt} fork={summary.parent !== null} />
        </span>
        {summary.subject == null ? null : <ThreadSubjectLink subject={summary.subject} link={false} />}
      </Link>
    </li>
  );
}
