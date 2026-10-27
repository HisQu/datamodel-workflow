import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { disconnect, listExternalConnections, type ProviderStatus, type RemoteRevocation } from "../../../api/externalConnectionsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import HelpArticleLink from "../../help/HelpArticleLink";
import { connectAndReturnHere } from "./connectProvider";

/**
 * Profile → Connections (ADR-0035, built provisionally): the person's own connections to
 * outside services such as GitHub. They let DMW read what the person allows there; they are
 * not a way to sign in to DMW.
 */
export default function ExternalConnections() {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listExternalConnections(signal), []);
  const { state, reload } = useLoad(load);
  return (
    <section aria-labelledby="profile-connections-title" className="mt-8 border-t pt-6">
      <h2 id="profile-connections-title" className="app-title text-lg font-semibold">{t("profile.connections.title")}</h2>
      <p className="app-help-text mt-1 text-sm">{t("profile.connections.hint")}</p>
      <p className="mt-1"><HelpArticleLink article="githubConnection" /></p>
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} className="mt-3" /> : null}
      {state.status === "loaded" ? (
        <ul className="app-divide-y mt-3">
          {state.value.map((status) => <ProviderRow key={status.provider} status={status} onChanged={reload} />)}
        </ul>
      ) : null}
    </section>
  );
}

function ProviderRow({ status, onChanged }: { status: ProviderStatus; onChanged: () => void }) {
  const { t } = useTranslation();
  const submission = useSubmission();
  const [revocation, setRevocation] = useState<RemoteRevocation | null>(null);
  const provider = status.displayName;
  const connection = status.connection?.state === "revoked" ? null : status.connection;
  const busy = submission.state.status === "submitting";
  const connect = () => { submission.submit(() => connectAndReturnHere(status.provider)); };

  return (
    <li className="space-y-2 py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="font-medium">{provider}</p>
          {status.off !== null ? <p className="app-help-text text-sm">{t(`profile.connections.off.${status.off}`, { provider })}</p> : null}
          {status.off === null && connection?.state === "active" ? <p className="app-help-text text-sm">{t("profile.connections.connectedAs", { login: connection.accountLogin })}</p> : null}
          {status.off === null && connection?.state === "needs_reconnect" ? <p className="app-help-text text-sm">{t("profile.connections.needsReconnect", { provider })}</p> : null}
          {status.off === null && connection === null ? <p className="app-help-text text-sm">{t("profile.connections.notConnected")}</p> : null}
        </div>
        {status.off === null ? (
          <div className="flex flex-wrap gap-2">
            {connection?.state === "active" ? null : (
              <AppButton size="sm" variant="primary" disabled={busy} onClick={connect}>
                {t(connection === null ? "profile.connections.connect" : "profile.connections.connectAgain", { provider })}
              </AppButton>
            )}
            {connection === null ? null : (
              <AppButton size="sm" variant="secondary" disabled={busy}
                onClick={() => {
                  setRevocation(null);
                  submission.submit(async () => { setRevocation(await disconnect(connection.id)); onChanged(); });
                }}>
                {t("profile.connections.disconnect")}
              </AppButton>
            )}
          </div>
        ) : null}
      </div>
      {connection === null ? null : <p className="app-help-text text-sm">{t("profile.connections.disconnectHint")}</p>}
      {connection?.state === "active" && status.installationUrl !== null ? (
        <p className="text-sm">
          <a className="app-link underline" href={status.installationUrl} target="_blank" rel="noopener noreferrer">{t("profile.connections.install")}</a>{" "}
          <span className="app-help-text">{t("profile.connections.installHint")}</span>
        </p>
      ) : null}
      {revocation !== null ? (
        <StatusMessage tone={revocation === "revoked" ? "success" : "warning"}>{t(`profile.connections.disconnected.${revocation}`, { provider })}</StatusMessage>
      ) : null}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} /> : null}
    </li>
  );
}
