import { ArrowsRightLeftIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";

interface ThreadRowMetaProps {
  /** The host's name; `null` when the viewer hosts the Thread, which needs no saying. */
  hostName: string | null;
  lastActivityAt: string;
  fork: boolean;
}

/** A listed Thread's host and last activity, as "Ada, 6 hr. ago", with a fork marked by its icon. */
export default function ThreadRowMeta({ hostName, lastActivityAt, fork }: ThreadRowMetaProps) {
  const { t, i18n } = useTranslation();
  const time = (
    <time dateTime={lastActivityAt} title={formatDateTime(lastActivityAt, i18n.resolvedLanguage)}>
      {formatTimeAgo(lastActivityAt, i18n.resolvedLanguage)}
    </time>
  );
  return (
    <span className="app-text-muted flex min-w-0 items-center gap-1.5 text-[11px]">
      {fork ? <ArrowsRightLeftIcon className="h-3 w-3 shrink-0" aria-label={t("threads.list.fork")} /> : null}
      <span className="min-w-0 truncate">
        {hostName === null ? time : <>{hostName}, {time}</>}
      </span>
    </span>
  );
}
