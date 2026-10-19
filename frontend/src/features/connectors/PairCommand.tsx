import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readConnectorServerAddress } from "../../api/connectorsApi";
import { useLoad } from "../../shared/loading/useLoad";
import { classNames } from "../../ui/styles/classNames";

/**
 * `dmw-connector pair <address>`, with the address connectors pair with as the server
 * reports it (`threads.connector_hub.public_origin`, Q-65). Where the web app is served is
 * not decided here (Q-35): the command names the configured address, which may differ from
 * this page's origin in development.
 */
export default function PairCommand({ className }: { className?: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readConnectorServerAddress(signal), []);
  const { state } = useLoad(load);

  if (state.status === "loading") {
    return null;
  }
  if (state.status === "loaded" && state.value === null) {
    return <p className={classNames("app-text-muted text-xs", className)}>{t("connectors.pairCommand.notConfigured")}</p>;
  }
  // If the address cannot be read, this page's origin is the best guess.
  const address = state.status === "loaded" ? state.value : window.location.origin;
  return (
    <code className={classNames("app-code-line block w-fit px-2 py-1 font-mono text-xs", className)}>
      dmw-connector pair {address}
    </code>
  );
}
