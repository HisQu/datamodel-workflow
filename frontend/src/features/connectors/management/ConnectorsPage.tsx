import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { useLoad } from "../../../shared/loading/useLoad";
import ProviderCards from "../providers/ProviderCards";
import SetUpMyPcButton from "../setup/SetUpMyPcButton";
import { GUIDE_STARTS_AT_PAIRING } from "../setup/useConnectorSetup";
import { pcConnectorsOf } from "../setup/setupProgress";
import ConnectorPcLine from "./ConnectorPcLine";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import HelpArticleLink from "../../help/HelpArticleLink";

/**
 * `/profile/connectors` (F46, F49, F78): status first. With no PC yet, only "Set up my PC";
 * otherwise each PC on one line, with its details on request, then one card per provider with
 * its action, and "Connect another PC" last. What a connector does is the help article ("?").
 */
export default function ConnectorsPage() {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state, reload } = useLoad(load);

  return (
    <div className="w-full max-w-3xl space-y-6">
      <div className="space-y-1">
        <h1 className="app-title text-xl font-semibold">{t("connectors.list.title")}</h1>
        <p className="app-text-muted text-sm">{t("connectors.list.intro")}</p>
      </div>
      <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />
      {state.status === "loaded" ? <ConnectorsOverview connectors={state.value} onRevoked={reload} /> : null}
    </div>
  );
}

function ConnectorsOverview({ connectors, onRevoked }: { connectors: readonly ListedConnector[]; onRevoked: () => void }) {
  const { t } = useTranslation();
  const active = connectors.filter((connector) => connector.state === "active");
  const pcs = pcConnectorsOf(connectors);
  return (
    <>
      {pcs.length > 0 ? null : (
        <section className="app-card space-y-3 p-4" aria-labelledby="connector-status">
          <h2 id="connector-status" className="app-title text-base font-semibold">{t("connectors.list.noPc")}</h2>
          <SetUpMyPcButton />
        </section>
      )}
      {active.length === 0 ? null : (
        <section className="space-y-2" aria-labelledby="connector-pcs">
          <h2 id="connector-pcs" className="app-label text-sm">{t("connectors.list.pcsTitle", { count: active.length })}</h2>
          <ul className="space-y-2">
            {active.map((connector) => <ConnectorPcLine key={connector.connectorId} connector={connector} onRevoked={onRevoked} />)}
          </ul>
        </section>
      )}
      {pcs.length === 0 ? null : (
        <>
          <section className="space-y-2" aria-labelledby="connector-providers">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="connector-providers" className="app-title text-base font-semibold">{t("connectors.providers.title")}</h2>
              <HelpArticleLink article="agents" />
            </div>
            <ProviderCards connectors={pcs} />
          </section>
          <ButtonLink to={appPaths.connectorSetup()} state={GUIDE_STARTS_AT_PAIRING} size="xs">
            {t("connectors.list.connectAnother")}
          </ButtonLink>
        </>
      )}
    </>
  );
}
