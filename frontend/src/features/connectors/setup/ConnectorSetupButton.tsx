import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import { classNames } from "../../../ui/styles/classNames";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { glowsFor, GUIDE_STARTS_AT_ONCE, useConnectorSetup } from "./useConnectorSetup";

/**
 * "Connect your PC", wherever a model is picked (F32): it leads to the guided setup while no
 * connector of the person's own PC is connected, and goes away once one is. A "DMW server" host
 * does not count. When nothing of theirs is connected at all, nothing can run, and it says that
 * cloud models need an administrator's permission (ADR-0023's key-use grants; the server checks).
 */
export default function ConnectorSetupButton({ className }: { className?: string }) {
  const { t } = useTranslation();
  const { state } = useConnectorSetup();
  if (state.status !== "loaded" || state.value.progress.pcConnectorOnline) {
    return null;
  }
  const { progress } = state.value;
  return (
    <div className={classNames("space-y-2", className)}>
      {progress.anyConnectorOnline ? null : (
        <StatusMessage tone="info" title={t("connectors.setup.button.nothingRunsTitle")}>
          <p>{t("connectors.setup.button.cloudNeedsPermission")}</p>
        </StatusMessage>
      )}
      <Link to={appPaths.connectorSetup()} state={GUIDE_STARTS_AT_ONCE} className={classNames(buttonClassName("secondary", "sm"), glowsFor(state.value) && "app-connector-glow")}>
        {t("connectors.setup.button.label")}
      </Link>
    </div>
  );
}
