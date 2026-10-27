import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { useLoad } from "../../../shared/loading/useLoad";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import ConnectorExplanation from "../ConnectorExplanation";
import PairCommand from "../PairCommand";
import ConnectorCard from "./ConnectorCard";
import SetupGuideLink from "../setup/SetupGuideLink";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import EmptyState from "../../../ui/feedback/EmptyState";

/** `/profile/connectors`: the user's paired connectors, and revoking them. */
export default function ConnectorsPage() {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state, reload } = useLoad(load);

  return (
    <div className="w-full max-w-2xl space-y-6">
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="app-title text-xl font-semibold">{t("connectors.list.title")}</h1>
          <SetupGuideLink />
        </div>
        <p className="app-text-muted text-sm">{t("connectors.list.intro")}</p>
        <p className="app-text text-sm">{t("connectors.list.pairHint")}</p>
        <PairCommand />
        <Link to={appPaths.connectorPairing()} className="app-action-link inline-block text-sm font-semibold">
          {t("connectors.list.enterCode")}
        </Link>
      </div>
      <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />
      {state.status === "loaded" ? <ConnectorLists connectors={state.value} onRevoked={reload} /> : null}
      <ConnectorExplanation />
    </div>
  );
}

function ConnectorLists({ connectors, onRevoked }: { connectors: readonly ListedConnector[]; onRevoked: () => void }) {
  const { t } = useTranslation();
  const [revokedExpanded, setRevokedExpanded] = useState(false);
  const active = connectors.filter((connector) => connector.state === "active");
  const revoked = connectors.filter((connector) => connector.state === "revoked");

  return (
    <>
      {active.length === 0 ? (
        <EmptyState>
          {revoked.length === 0 ? t("connectors.list.empty") : t("connectors.list.noneActive")}
        </EmptyState>
      ) : (
        <ul className="space-y-3" aria-label={t("connectors.list.activeLabel")}>
          {active.map((connector) => (
            <ConnectorCard key={connector.connectorId} connector={connector} onRevoked={onRevoked} />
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
          <ul className="space-y-3">
            {revoked.map((connector) => (
              <ConnectorCard key={connector.connectorId} connector={connector} onRevoked={onRevoked} />
            ))}
          </ul>
        </ExpandableSection>
      )}
    </>
  );
}
