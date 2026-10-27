import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import { classNames } from "../../../ui/styles/classNames";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { glowsFor, useConnectorSetup } from "./useConnectorSetup";

/**
 * "Connect your PC", wherever a model is picked (F32): it leads to the guided setup while no
 * connector of the person's own PC is connected, and goes away once one is. A "DMW server" host
 * does not count. When nothing of theirs is connected at all, nothing can run, and it says that
 * cloud models need an administrator's permission (ADR-0023's key-use grants; the server checks).
 * `inline`: the button alone, small, for a line that already says why (F55, a Thread's hosting line).
 */
export default function ConnectorSetupButton({ className, inline = false }: { className?: string; inline?: boolean }) {
  const { t } = useTranslation();
  const { state } = useConnectorSetup();
  if (state.status !== "loaded" || state.value.progress.pcConnectorOnline) {
    return null;
  }
  const { progress } = state.value;
  const button = (
    <Link to={appPaths.connectorSetup()} className={classNames(buttonClassName("secondary", inline ? "xs" : "sm"), glowsFor(state.value) && "app-connector-glow", inline && className)}>
      {t("connectors.setup.button.label")}
    </Link>
  );
  if (inline) return button;
  return (
    <div className={classNames("space-y-2", className)}>
      {progress.anyConnectorOnline ? null : (
        <StatusMessage tone="info" title={t("connectors.setup.button.nothingRunsTitle")}>
          <p>{t("connectors.setup.button.cloudNeedsPermission")}</p>
        </StatusMessage>
      )}
      {button}
    </div>
  );
}
