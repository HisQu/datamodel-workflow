import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import { classNames } from "../../../ui/styles/classNames";
import { useConnectorSetupGlow } from "./useConnectorSetup";

/** The guide's own button on Profile › Connectors, always there (OB-5); it glows while the guide waits (F32). */
export default function SetupGuideLink() {
  const { t } = useTranslation();
  const glows = useConnectorSetupGlow();
  return (
    <Link to={appPaths.connectorSetup()} className={classNames(buttonClassName("secondary", "sm"), glows && "app-connector-glow")}>
      {t("connectors.setup.profileLink")}
    </Link>
  );
}
