import { useState } from "react";
import { useTranslation } from "react-i18next";
import { revokeConnector, type ListedConnector } from "../../../api/connectorsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { isProblemWithCode, toUiError } from "../../../errors/uiError";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { classNames } from "../../../ui/styles/classNames";
import ConnectorDeviceDetails from "../ConnectorDeviceDetails";

interface ConnectorCardProps {
  connector: ListedConnector;
  onRevoked: () => void;
}

/**
 * One paired connector: its PC, whether it is online or when it was last seen (Q-57), the
 * agents and API routes it reported, when it was paired (and revoked), and revoking it.
 */
export default function ConnectorCard({ connector, onRevoked }: ConnectorCardProps) {
  const { t, i18n } = useTranslation();
  const active = connector.state === "active";

  return (
    <li className={classNames("app-card space-y-3 p-4", !active && "app-card-muted")}>
      <div className="flex items-center justify-between gap-3">
        <h3 className="app-title truncate text-base font-semibold">{connector.device.label}</h3>
        <span className={classNames("app-chip shrink-0 px-2 py-0.5 text-xs", active ? "app-chip-success" : "app-chip-danger")}>
          {t(`connectors.states.${connector.state}`)}
        </span>
      </div>
      <ConnectorDeviceDetails
        device={connector.device}
        showLabel={false}
        trailingRows={
          <>
            {active ? <PresenceRows connector={connector} /> : null}
            <DefinitionListItem term={t("connectors.list.pairedAt")}>
              {formatDateTime(connector.pairedAt, i18n.resolvedLanguage)}
            </DefinitionListItem>
            {connector.revokedAt === null ? null : (
              <DefinitionListItem term={t("connectors.list.revokedAt")}>
                {formatDateTime(connector.revokedAt, i18n.resolvedLanguage)}
              </DefinitionListItem>
            )}
          </>
        }
      />
      {active ? <RevokeControl connector={connector} onRevoked={onRevoked} /> : null}
    </li>
  );
}

function PresenceRows({ connector }: { connector: ListedConnector }) {
  const { t, i18n } = useTranslation();
  const { status } = connector;
  const routes = [
    ...status.agents.map((agent) => t("connectors.list.reportedRoute", { name: agent.title ?? agent.agentId, status: t(`connectors.agentStatus.${agent.status}`), count: agent.models.length })),
    ...status.apiRoutes.map((route) => t("connectors.list.reportedRoute", { name: route.routeId, status: t(`connectors.agentStatus.${route.status}`), count: route.models.length })),
  ];
  return (
    <>
      <DefinitionListItem term={t("connectors.list.presence")}>
        {status.online
          ? t("connectors.list.online")
          : status.lastSeenAt === null
            ? t("connectors.list.neverSeen")
            : (
                <time dateTime={status.lastSeenAt} title={formatDateTime(status.lastSeenAt, i18n.resolvedLanguage)}>
                  {t("connectors.list.lastSeen", { when: formatTimeAgo(status.lastSeenAt, i18n.resolvedLanguage) })}
                </time>
              )}
      </DefinitionListItem>
      <DefinitionListItem term={t("connectors.list.reported")}>
        {status.reportReceivedAt === null ? t("connectors.list.noReport") : routes.length === 0 ? t("connectors.list.noRoutes") : routes.join(" · ")}
      </DefinitionListItem>
    </>
  );
}

/** Revoking asks once more, because a revoked connector cannot be brought back. */
function RevokeControl({ connector, onRevoked }: ConnectorCardProps) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);
  const { state, submit } = useSubmission();
  const revoking = state.status === "submitting";

  if (!confirming) {
    return (
      <AppButton
        type="button"
        variant="danger"
        size="sm"
        onClick={() => {
          setConfirming(true);
        }}
      >
        {t("connectors.list.revoke")}
      </AppButton>
    );
  }

  return (
    <div className="space-y-3" role="group" aria-label={t("connectors.list.revokeConfirmTitle", { label: connector.device.label })}>
      <p className="app-text text-sm">{t("connectors.list.revokeConfirmMessage", { label: connector.device.label })}</p>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <div className="flex flex-wrap gap-3">
        <AppButton
          type="button"
          variant="dangerSolid"
          size="sm"
          disabled={revoking}
          onClick={() => {
            submit(async () => {
              try {
                await revokeConnector(connector.connectorId);
              } catch (caught) {
                // Revoked meanwhile (another tab, an administrator): the list shows it so.
                if (!isProblemWithCode(toUiError(caught), "illegal_state_transition")) {
                  throw caught;
                }
              }
              onRevoked();
            });
          }}
        >
          {revoking ? t("connectors.list.revoking") : t("connectors.list.revokeConfirm")}
        </AppButton>
        <AppButton
          type="button"
          variant="secondary"
          size="sm"
          disabled={revoking}
          onClick={() => {
            setConfirming(false);
          }}
        >
          {t("common.cancel")}
        </AppButton>
      </div>
    </div>
  );
}
