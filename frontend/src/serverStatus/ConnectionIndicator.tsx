import { ServerIcon } from "@heroicons/react/16/solid";
import { useTranslation } from "react-i18next";
import TopbarStatus, { type TopbarStatusTone } from "../ui/feedback/TopbarStatus";
import { classNames } from "../ui/styles/classNames";
import type { ServerConnectionStatus } from "./serverConnection";
import { useServerConnection } from "./useServerConnection";

const TONE: Record<ServerConnectionStatus, TopbarStatusTone> = {
  checking: "checking",
  connected: "connected",
  databaseUnavailable: "degraded",
  faulty: "degraded",
  unreachable: "offline",
  timedOut: "offline",
};

/**
 * Top bar indicator of the server connection, from the readiness check. Click to re-check.
 * Hovering or focusing it explains the status; screen readers get the same explanation.
 */
export default function ConnectionIndicator({ className }: { className?: string }) {
  const { t } = useTranslation();
  const { connection, checkNow } = useServerConnection();
  const label = t(`connection.status.${connection.status}`);

  return (
    <span className={classNames("inline-flex items-center", className)}>
      <TopbarStatus
        icon={ServerIcon}
        tone={TONE[connection.status]}
        label={label}
        explanation={t(`connection.explanation.${connection.status}`)}
        ariaLabel={t("connection.checkAgainAria", { status: label })}
        action={{ onClick: checkNow }}
      />
    </span>
  );
}
