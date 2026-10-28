import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readConnectorServerAddress } from "../../api/connectorsApi";
import { useLoad } from "../../shared/loading/useLoad";
import { classNames } from "../../ui/styles/classNames";
import CommandLine from "./CommandLine";

/**
 * `dmw-connector pair <address>`, with the address connectors pair with as the server reports
 * it (`threads.connector_hub.public_origin`). App and API share that one origin (Q-35, Q-65),
 * so the pairing link always lands on this web app.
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
  return <CommandLine command={`dmw-connector pair ${address}`} className={className} />;
}
