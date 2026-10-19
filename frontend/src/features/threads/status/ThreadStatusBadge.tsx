import { useTranslation } from "react-i18next";
import SpinnerIcon from "../../../ui/feedback/SpinnerIcon";
import { classNames } from "../../../ui/styles/classNames";
import type { ThreadDisplayStatus } from "./threadStatus";

const CHIP_CLASS: Record<ThreadDisplayStatus, string> = {
  live: "app-chip-success",
  working: "app-chip-info",
  waitingForHuman: "app-chip-warning",
  failed: "app-chip-danger",
  saved: "",
  closed: "",
};

interface ThreadStatusBadgeProps {
  status: ThreadDisplayStatus;
  compact?: boolean;
  className?: string;
}

/** One status per Thread, the same in the list and on the page. */
export default function ThreadStatusBadge({ status, compact = false, className }: ThreadStatusBadgeProps) {
  const { t } = useTranslation();
  return (
    <span
      className={classNames("app-chip inline-flex shrink-0 items-center gap-1", compact ? "px-1.5 py-0 text-[10px]" : "px-2 py-0.5 text-xs", CHIP_CLASS[status], className)}
      title={t(`threads.status.${status}.explanation`)}
    >
      {status === "working" ? <SpinnerIcon className="h-3 w-3" /> : null}
      {t(`threads.status.${status}.label`)}
    </span>
  );
}
