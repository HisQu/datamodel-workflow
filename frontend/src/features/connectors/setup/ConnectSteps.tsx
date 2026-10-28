import { useTranslation } from "react-i18next";
import { appPaths } from "../../../shared/routing/appPaths";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import GetTheConnector, { ConnectThisPc } from "../GetTheConnector";
import PairCommand from "../PairCommand";

/**
 * Connecting a PC that has no connector yet (F78, F85, F86): download it, open it, enter the
 * code it shows. The server sees a pairing only, never an installation, so the steps don't
 * claim one. The pair command stays the backup for people who use a terminal (F47), folded
 * away; building from source is not that backup. The setup guide's pair step and Profile ›
 * Connect this PC share it.
 */
export default function ConnectSteps() {
  const { t } = useTranslation();
  return (
    <div className="space-y-4">
      <ol className="list-decimal space-y-4 pl-5 marker:font-semibold">
        <li className="space-y-2">
          <h3 className="app-title text-sm font-semibold">{t("connectors.connect.download")}</h3>
          <GetTheConnector />
        </li>
        <li className="space-y-2">
          <h3 className="app-title text-sm font-semibold">{t("connectors.connect.open")}</h3>
          <ConnectThisPc />
        </li>
        <li className="space-y-2">
          <h3 className="app-title text-sm font-semibold">{t("connectors.connect.enterCode")}</h3>
          <ButtonLink to={appPaths.connectorPairing()} size="xs">{t("connectors.list.enterCode")}</ButtonLink>
        </li>
      </ol>
      {/* The terminal's way stays, folded away: a historian needs the three steps (TR-A1-05). */}
      <details className="app-help-text text-xs">
        <summary className="cursor-pointer">{t("connectors.connect.useCommand")}</summary>
        <PairCommand className="mt-1" />
      </details>
    </div>
  );
}
