import { useTranslation } from "react-i18next";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import { appPaths } from "../../../shared/routing/appPaths";
import { GUIDE_STARTS_AT_ONCE, useConnectorSetupGlow } from "./useConnectorSetup";

/**
 * "Set up my PC", leading Profile › Connectors (F46): it opens the guided setup at the current
 * step, without the welcome; it glows while the guide waits (F32).
 */
export default function SetUpMyPcButton() {
  const { t } = useTranslation();
  const glows = useConnectorSetupGlow();
  return (
    <ButtonLink to={appPaths.connectorSetup()} state={GUIDE_STARTS_AT_ONCE} variant="primary" size="md" className={glows ? "app-connector-glow" : undefined}>
      {t("connectors.setup.setUpMyPc")}
    </ButtonLink>
  );
}
