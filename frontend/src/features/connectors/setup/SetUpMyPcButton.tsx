import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import { classNames } from "../../../ui/styles/classNames";
import { GUIDE_STARTS_AT_ONCE, useConnectorSetupGlow } from "./useConnectorSetup";

/**
 * "Set up my PC", leading Profile › Connectors (F46): it opens the guided setup at the current
 * step, without the welcome; it glows while the guide waits (F32).
 */
export default function SetUpMyPcButton() {
  const { t } = useTranslation();
  const glows = useConnectorSetupGlow();
  return (
    <Link to={appPaths.connectorSetup()} state={GUIDE_STARTS_AT_ONCE} className={classNames(buttonClassName("primary", "md"), glows && "app-connector-glow")}>
      {t("connectors.setup.setUpMyPc")}
    </Link>
  );
}
