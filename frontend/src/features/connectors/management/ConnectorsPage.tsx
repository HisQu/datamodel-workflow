import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { useLoad } from "../../../shared/loading/useLoad";
import ProviderCards from "../providers/ProviderCards";
import ConnectSteps from "../setup/ConnectSteps";
import { GUIDE_STARTS_AT_PAIRING } from "../setup/useConnectorSetup";
import { pcConnectorsOf } from "../setup/setupProgress";
import ConnectorPcLine from "./ConnectorPcLine";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import HelpArticleLink from "../../help/HelpArticleLink";

/**
 * `/profile/connectors` (F46, F49, F78, F86): whether this PC is connected comes first. With no
 * PC yet, the steps that connect it; otherwise this PC on one line, or each PC when there are
 * several, with details on request, then one card per provider with its action, and "Connect
 * another PC" last. What a connector does is the help article ("?").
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
      {/* The server may well have answered: the list is what failed (TR-B5-04). */}
      <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} failedTitle={t("connectors.list.loadFailed")} />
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
        <section className="app-card space-y-4 p-4" aria-label={t("connectors.list.noPc")}>
          <EmptyState>{t("connectors.list.noPc")}</EmptyState>
          <ConnectSteps />
        </section>
      )}
      {active.length === 0 ? null : (
        // One PC is this PC (F78); a list only when there really are several (F86). A server
        // host a key-use grant paired is not a PC, so it never reads as this one.
        <section className="space-y-2" aria-labelledby="connector-pcs">
          <h2 id="connector-pcs" className="app-label text-sm">
            {t(active.length === 1 && pcs.length === 1 ? "connectors.list.thisPc" : "connectors.list.yourPcs")}
          </h2>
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
