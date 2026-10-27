import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { refreshConnectorCapabilities, type ListedConnector } from "../../../api/connectorsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import ConnectorExplanation from "../ConnectorExplanation";
import PairCommand from "../PairCommand";
import ConnectorRoutes from "../management/ConnectorRoutes";
import { pcConnectorsOf } from "./setupProgress";

/**
 * The guide's step bodies (onboarding.md OB-1), each standing alone. Getting the connector and
 * API keys are today's instructions: how the connector is downloaded is still open (OB-3, OB-Q1).
 */

const COMMAND_CLASS = "app-code-line block w-fit px-2 py-1 font-mono text-xs";

export function WelcomeStep({ busy, onStart, onNotNow }: { busy: boolean; onStart: () => void; onNotNow: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-4">
      <p className="app-text text-sm">{t("connectors.setup.welcome.body")}</p>
      <ConnectorExplanation />
      <div className="flex flex-wrap gap-2">
        <AppButton variant="primary" size="sm" disabled={busy} onClick={onStart}>{t("connectors.setup.welcome.start")}</AppButton>
        <AppButton variant="secondary" size="sm" disabled={busy} onClick={onNotNow}>{t("connectors.setup.welcome.notNow")}</AppButton>
      </div>
    </div>
  );
}

export function ServerAddressStep({ isAdministrator }: { isAdministrator: boolean }) {
  const { t } = useTranslation();
  return isAdministrator ? (
    <p className="app-text text-sm">{t("connectors.setup.serverAddress.administrator")}</p>
  ) : (
    <StatusMessage tone="info">{t("connectors.setup.serverAddress.member")}</StatusMessage>
  );
}

/** Steps 2 and 3 together: the server cannot see an installation, only a pairing. */
export function PairStep() {
  const { t } = useTranslation();
  return (
    <div className="space-y-4">
      <section className="space-y-2">
        <h3 className="app-title text-sm font-semibold">{t("connectors.setup.get.title")}</h3>
        <p className="app-text text-sm">{t("connectors.setup.get.node")}</p>
        <p className="app-text text-sm">{t("connectors.setup.get.today")}</p>
      </section>
      <section className="space-y-2">
        <h3 className="app-title text-sm font-semibold">{t("connectors.setup.pair.title")}</h3>
        <p className="app-text text-sm">{t("connectors.setup.pair.body")}</p>
        <PairCommand />
        <p className="app-help-text text-xs">{t("connectors.setup.pair.notFound")}</p>
        <Link to={appPaths.connectorPairing()} className="app-action-link inline-block text-sm font-semibold">{t("connectors.list.enterCode")}</Link>
      </section>
      <p className="app-text-muted text-sm" role="status">{t("connectors.setup.pair.waiting")}</p>
    </div>
  );
}

export function StartStep() {
  const { t } = useTranslation();
  return (
    <div className="space-y-2">
      <p className="app-text text-sm">{t("connectors.setup.start.body")}</p>
      <code className={COMMAND_CLASS}>dmw-connector run</code>
      <p className="app-text-muted text-sm" role="status">{t("connectors.setup.pair.waiting")}</p>
    </div>
  );
}

/** Step 5, with the optional API keys (step 6) as a hint: one usable route is enough. */
export function AgentsStep({ connectors, onChecked }: { connectors: readonly ListedConnector[]; onChecked: () => void }) {
  const { t } = useTranslation();
  const pcs = pcConnectorsOf(connectors).filter((connector) => connector.status.reportReceivedAt !== null);
  const online = pcs.filter((connector) => connector.status.online);
  const checkAgain = () => {
    // A free re-read on each connected PC (D17); its next report arrives with the next poll.
    void Promise.allSettled(online.map((connector) => refreshConnectorCapabilities(connector.connectorId, null))).then(onChecked);
  };
  return (
    <div className="space-y-3">
      <p className="app-text text-sm">{t("connectors.setup.agents.needOne")}</p>
      <p className="app-help-text text-xs">{t("connectors.setup.agents.login")}</p>
      <code className={COMMAND_CLASS}>dmw-connector agents login &lt;agent&gt;</code>
      <p className="app-help-text text-xs">{t("connectors.setup.keys.body")}</p>
      <code className={COMMAND_CLASS}>dmw-connector keys set &lt;name&gt;</code>
      {pcs.map((connector) => (
        <section key={connector.connectorId} className="space-y-1">
          <h3 className="app-title text-sm font-semibold">{connector.device.label}</h3>
          <ConnectorRoutes status={connector.status} />
        </section>
      ))}
      <AppButton variant="secondary" size="xs" disabled={online.length === 0} onClick={checkAgain}>{t("connectors.setup.check")}</AppButton>
    </div>
  );
}

export function DoneStep() {
  const { t } = useTranslation();
  return (
    <div className="space-y-3">
      <StatusMessage tone="success" title={t("connectors.setup.done.title")}>
        <p>{t("connectors.setup.done.body")}</p>
      </StatusMessage>
      <div className="flex flex-wrap gap-3 text-sm">
        <Link to={appPaths.sources()} className="app-action-link font-semibold">{t("connectors.setup.done.startThread")}</Link>
        <Link to={appPaths.profileConnectors()} className="app-action-link">{t("connectors.setup.done.connectors")}</Link>
      </div>
    </div>
  );
}
