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
import ConnectorRoutes from "./ConnectorRoutes";
import PcRename from "./PcRename";

interface ConnectorPcLineProps {
  connector: ListedConnector;
  onRevoked: () => void;
}

/**
 * One paired PC (F49, F78): its name and whether it is connected, or what to do to connect it.
 * Rename, the computer's own name once renamed, system, version, key fingerprint, the routes it
 * reported (Q-93) and Revoke wait behind Details. `onRevoked`: the list is read again.
 */
export default function ConnectorPcLine({ connector, onRevoked }: ConnectorPcLineProps) {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const [confirmingRevoke, setConfirmingRevoke] = useState(false);
  const { device } = connector;

  return (
    <li className="app-card-muted space-y-2 px-3 py-2 text-xs">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="app-title text-sm font-semibold">{connector.name}</span>
        <Presence connector={connector} />
        <AppButton type="button" variant="ghost" size="xs" className="ml-auto" aria-expanded={open} onClick={() => { setOpen((shown) => !shown); }}>
          {open ? t("connectors.list.hideDetails") : t("connectors.list.details")}
        </AppButton>
      </div>
      {open ? (
        <div className="space-y-2">
          <PcRename connector={connector} onRenamed={onRevoked} />
          <ConnectorDeviceDetails
            device={device}
            showLabel={connector.givenName !== null}
            trailingRows={<DefinitionListItem term={t("connectors.list.pairedAt")}>{formatDateTime(connector.pairedAt, i18n.resolvedLanguage)}</DefinitionListItem>}
          />
          {connector.status.reportReceivedAt === null ? null : <ConnectorRoutes status={connector.status} />}
          {confirmingRevoke ? (
            <RevokeConfirmation connector={connector} onRevoked={onRevoked} onCancel={() => { setConfirmingRevoke(false); }} />
          ) : (
            <AppButton type="button" variant="danger" size="xs" onClick={() => { setConfirmingRevoke(true); }}>
              {t("connectors.list.revoke")}
            </AppButton>
          )}
        </div>
      ) : null}
    </li>
  );
}

/** Connected, or, for a PC that is not, that its connector needs starting there (P-B: no button can do it). */
function Presence({ connector }: { connector: ListedConnector }) {
  const { t, i18n } = useTranslation();
  const { status } = connector;
  if (status.online) return <span className="app-text-muted">{t("connectors.list.online")}</span>;
  return (
    <span className="app-text-muted">
      {status.lastSeenAt === null ? null : (
        <time dateTime={status.lastSeenAt} title={formatDateTime(status.lastSeenAt, i18n.resolvedLanguage)}>
          {t("connectors.list.lastSeen", { when: formatTimeAgo(status.lastSeenAt, i18n.resolvedLanguage) })}
          {" · "}
        </time>
      )}
      {t("connectors.list.startOn", { pc: connector.name })}
    </span>
  );
}

/** Revoking asks once more, because a revoked connector cannot be brought back. */
function RevokeConfirmation({ connector, onRevoked, onCancel }: ConnectorPcLineProps & { onCancel: () => void }) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const revoking = state.status === "submitting";

  return (
    <div className="space-y-2" role="group" aria-label={t("connectors.list.revokeConfirmTitle", { label: connector.name })}>
      <p className="app-text text-sm">{t("connectors.list.revokeConfirmMessage", { label: connector.name })}</p>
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
