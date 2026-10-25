import { useTranslation } from "react-i18next";
import HoverTooltip from "../ui/overlays/HoverTooltip";
import { classNames } from "../ui/styles/classNames";
import type { ServerConnectionStatus } from "./serverConnection";
import { useServerConnection } from "./useServerConnection";

const DOT_CLASS: Record<ServerConnectionStatus, string> = {
  checking: "",
  connected: "app-connection-dot-connected",
  databaseUnavailable: "app-connection-dot-degraded",
  faulty: "app-connection-dot-degraded",
  unreachable: "app-connection-dot-offline",
};

/** Top bar indicator of the server connection, from the readiness check. Click to re-check. */
export default function ConnectionIndicator({ className }: { className?: string }) {
  const { t } = useTranslation();
  const { connection, checkNow } = useServerConnection();
  const label = t(`connection.status.${connection.status}`);

  return (
    <HoverTooltip
      width="md"
      className={className}
      tooltip={
        <>
          <span className="block font-medium">{label}</span>
          <span className="block">{t(`connection.explanation.${connection.status}`)}</span>
        </>
      }
    >
      <button
        type="button"
        onClick={checkNow}
        className="app-topbar-action app-topbar-nav-button"
        aria-label={t("connection.checkAgainAria", { status: label })}
      >
        <span className={classNames("app-connection-dot", DOT_CLASS[connection.status])} aria-hidden="true" />
        <span className="hidden 2xl:inline">{label}</span>
      </button>
    </HoverTooltip>
  );
}
