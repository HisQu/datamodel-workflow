import { useTranslation } from "react-i18next";
import { appPaths } from "../../../shared/routing/appPaths";
import { useConnectorSetupGlow } from "./useConnectorSetup";
import ButtonLink from "../../../ui/buttons/ButtonLink";

/** The guide's own button on Profile › Connectors, always there (OB-5); it glows while the guide waits (F32). */
export default function SetupGuideLink() {
  const { t } = useTranslation();
  const glows = useConnectorSetupGlow();
  return (
    <ButtonLink to={appPaths.connectorSetup()} className={glows ? "app-connector-glow" : undefined}>
      {t("connectors.setup.profileLink")}
    </ButtonLink>
  );
}
