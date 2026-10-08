import React from "react";
import { useTranslation } from "react-i18next";
import {
  ArrowPathIcon, CheckCircleIcon, ClockIcon, ExclamationTriangleIcon,
  EyeIcon, NoSymbolIcon, PencilSquareIcon, XCircleIcon,
} from "@heroicons/react/24/outline";
import { ThreadStatus, ThreadTask } from "../../threads/types";

type Icon = React.ComponentType<React.SVGProps<SVGSVGElement>>;
type Tone = "info" | "success" | "danger" | "working" | "neutral";

const PRESENTATION: Record<ThreadStatus, { tone: Tone; icon: Icon }> = {
  needs_input: { tone: "info", icon: PencilSquareIcon },
  needs_review: { tone: "info", icon: EyeIcon },
  accepted: { tone: "success", icon: CheckCircleIcon },
  completed: { tone: "neutral", icon: CheckCircleIcon },
  rejected: { tone: "danger", icon: XCircleIcon },
  failed: { tone: "danger", icon: ExclamationTriangleIcon },
  discarded: { tone: "danger", icon: XCircleIcon },
  running: { tone: "working", icon: ArrowPathIcon },
  queued: { tone: "working", icon: ClockIcon },
  cancelled: { tone: "neutral", icon: NoSymbolIcon },
};

interface Props {
  status: ThreadStatus;
  task?: ThreadTask;
  compact?: boolean;
}

export default function ThreadStatusBadge({ status, task, compact = false }: Props) {
  const { t } = useTranslation();
  const { tone, icon: StatusIcon } = PRESENTATION[status];
  const label = t(`threads.status.${status === "accepted" && task !== "annotation" ? "reviewed" : status}`);
  return <span className={`thread-status-badge app-chip ${tone !== "neutral" ? `app-chip-${tone}` : ""}${compact ? " thread-status-badge-compact" : ""}`}>
    <StatusIcon className="thread-status-icon" aria-hidden="true" />
    <span>{label}</span>
  </span>;
}
