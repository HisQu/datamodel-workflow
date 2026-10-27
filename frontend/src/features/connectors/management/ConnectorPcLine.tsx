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
import ConnectorDeviceDetails from "../ConnectorDeviceDetails";
import { platformText } from "../devicePlatform";
import ConnectorRoutes from "./ConnectorRoutes";

interface ConnectorPcLineProps {
  connector: ListedConnector;
  onRevoked: () => void;
}

/**
 * One paired PC, secondary to the provider cards (F49): its name, system, connector version
 * and whether it is online (Q-57), with its details (key fingerprint, pairing, the routes it
 * reported with their fact sources, Q-93) on request, and revoking it.
 */
export default function ConnectorPcLine({ connector, onRevoked }: ConnectorPcLineProps) {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const [confirmingRevoke, setConfirmingRevoke] = useState(false);
  const active = connector.state === "active";
  const { device } = connector;

  return (
    <li className="app-card-muted space-y-2 px-3 py-2 text-xs">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="app-title text-sm font-semibold">{device.label}</span>
        <span className="app-text-muted">{platformText(device)} · {t("connectors.list.versionShort", { version: device.connectorVersion })}</span>
        <span className="app-text-muted">{active ? <Presence connector={connector} /> : t("connectors.states.revoked")}</span>
        <span className="ml-auto flex gap-2">
          <AppButton type="button" variant="ghost" size="xs" aria-expanded={open} onClick={() => { setOpen((shown) => !shown); }}>
            {open ? t("connectors.list.hideDetails") : t("connectors.list.details")}
          </AppButton>
          {active && !confirmingRevoke ? (
            <AppButton type="button" variant="danger" size="xs" onClick={() => { setConfirmingRevoke(true); }}>
              {t("connectors.list.revoke")}
            </AppButton>
          ) : null}
        </span>
      </div>
      {active && confirmingRevoke ? <RevokeConfirmation connector={connector} onRevoked={onRevoked} onCancel={() => { setConfirmingRevoke(false); }} /> : null}
      {open ? (
        <div className="space-y-2">
          <ConnectorDeviceDetails
            device={device}
            showLabel={false}
            trailingRows={
              <>
                <DefinitionListItem term={t("connectors.list.pairedAt")}>{formatDateTime(connector.pairedAt, i18n.resolvedLanguage)}</DefinitionListItem>
                {connector.revokedAt === null ? null : (
                  <DefinitionListItem term={t("connectors.list.revokedAt")}>{formatDateTime(connector.revokedAt, i18n.resolvedLanguage)}</DefinitionListItem>
                )}
              </>
            }
          />
          {active && connector.status.reportReceivedAt !== null ? <ConnectorRoutes status={connector.status} /> : null}
        </div>
      ) : null}
    </li>
  );
}

function Presence({ connector }: { connector: ListedConnector }) {
  const { t, i18n } = useTranslation();
  const { status } = connector;
  if (status.online) return <>{t("connectors.list.online")}</>;
  if (status.lastSeenAt === null) return <>{t("connectors.list.neverSeen")}</>;
  return (
    <time dateTime={status.lastSeenAt} title={formatDateTime(status.lastSeenAt, i18n.resolvedLanguage)}>
      {t("connectors.list.lastSeen", { when: formatTimeAgo(status.lastSeenAt, i18n.resolvedLanguage) })}
    </time>
  );
}

/** Revoking asks once more, because a revoked connector cannot be brought back. */
function RevokeConfirmation({ connector, onRevoked, onCancel }: ConnectorPcLineProps & { onCancel: () => void }) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const revoking = state.status === "submitting";

  return (
    <div className="space-y-2" role="group" aria-label={t("connectors.list.revokeConfirmTitle", { label: connector.device.label })}>
      <p className="app-text text-sm">{t("connectors.list.revokeConfirmMessage", { label: connector.device.label })}</p>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <div className="flex flex-wrap gap-2">
        <AppButton
          type="button"
          variant="dangerSolid"
          size="xs"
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
        <AppButton type="button" variant="secondary" size="xs" disabled={revoking} onClick={onCancel}>
          {t("common.cancel")}
        </AppButton>
      </div>
    </div>
  );
}
