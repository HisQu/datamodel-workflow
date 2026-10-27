import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { useLoad } from "../../../shared/loading/useLoad";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import GetTheConnector from "../GetTheConnector";
import PairCommand from "../PairCommand";
import ProviderCards from "../providers/ProviderCards";
import SetUpMyPcButton from "../setup/SetUpMyPcButton";
import ConnectorPcLine from "./ConnectorPcLine";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import EmptyState from "../../../ui/feedback/EmptyState";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import HelpArticleLink from "../../help/HelpArticleLink";

/**
 * `/profile/connectors` (F46, F49): "Set up my PC" first, the pair command as the alternative;
 * then one card per provider on the person's PCs, and the PCs themselves as secondary lines
 * with their details and Revoke. What a connector does is the page's help article ("?").
 */
export default function ConnectorsPage() {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state, reload } = useLoad(load);

  return (
    <div className="w-full max-w-3xl space-y-6">
      <div className="space-y-3">
        <h1 className="app-title text-xl font-semibold">{t("connectors.list.title")}</h1>
        <p className="app-text-muted text-sm">{t("connectors.list.intro")}</p>
        <SetUpMyPcButton />
        <GetTheConnector />
        <div className="space-y-2">
          <p className="app-help-text text-xs">{t("connectors.list.pairAlternative")}</p>
          <PairCommand />
          <ButtonLink to={appPaths.connectorPairing()} size="xs">
            {t("connectors.list.enterCode")}
          </ButtonLink>
        </div>
      </div>
      <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />
      {state.status === "loaded" ? (
        <>
          <section className="space-y-2" aria-labelledby="connector-providers">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="connector-providers" className="app-title text-base font-semibold">{t("connectors.providers.title")}</h2>
              <HelpArticleLink article="agents" />
            </div>
            <ProviderCards connectors={state.value} />
          </section>
          <ConnectorLists connectors={state.value} onRevoked={reload} />
        </>
      ) : null}
    </div>
  );
}

function ConnectorLists({ connectors, onRevoked }: { connectors: readonly ListedConnector[]; onRevoked: () => void }) {
  const { t } = useTranslation();
  const [revokedExpanded, setRevokedExpanded] = useState(false);
  const active = connectors.filter((connector) => connector.state === "active");
  const revoked = connectors.filter((connector) => connector.state === "revoked");

  return (
    <section className="space-y-2" aria-labelledby="connector-pcs">
      <h2 id="connector-pcs" className="app-label text-sm">{t("connectors.list.pcsTitle", { count: active.length })}</h2>
      {active.length === 0 ? (
        <EmptyState>
          {revoked.length === 0 ? t("connectors.list.empty") : t("connectors.list.noneActive")}
        </EmptyState>
      ) : (
        <ul className="space-y-2" aria-label={t("connectors.list.activeLabel")}>
          {active.map((connector) => (
            <ConnectorPcLine key={connector.connectorId} connector={connector} onRevoked={onRevoked} />
          ))}
        </ul>
      )}
      {revoked.length === 0 ? null : (
        <ExpandableSection
          title={t("connectors.list.revokedTitle", { count: revoked.length })}
          expanded={revokedExpanded}
          onToggle={() => {
            setRevokedExpanded((expanded) => !expanded);
          }}
          bodyClassName="p-4"
        >
          <ul className="space-y-2">
            {revoked.map((connector) => (
              <ConnectorPcLine key={connector.connectorId} connector={connector} onRevoked={onRevoked} />
            ))}
          </ul>
        </ExpandableSection>
      )}
    </section>
  );
}
