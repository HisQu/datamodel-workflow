import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { FORM_DIVIDED_LIST_CLASS, FORM_SECTION_HEADING_CLASS } from "../../ui/styles/formStyles";
import GrantForm from "./GrantForm";
import GrantRow from "./GrantRow";
import KeyForm from "./KeyForm";
import { changeServerKey, listActiveAccounts, readServerKeys, revokeServerKey, type ServerKey } from "./serverKeysApi";
import Chip from "../../ui/feedback/Chip";
import ConfirmAction from "../../ui/overlays/ConfirmAction";

/**
 * Server keys (account administrators; ADR-0023, built provisionally): the installation's
 * API keys, write-only, and who may use them within which budget. Each grant gives its user a
 * "DMW server" host, so they can run Threads from the browser without a connector.
 */
export default function ServerKeysPage() {
  const { t } = useTranslation();
  const load = useCallback(
    async (signal: AbortSignal) => {
      const [overview, accounts] = await Promise.all([readServerKeys(signal), listActiveAccounts(signal)]);
      return { overview, accounts };
    },
    [],
  );
  const { state, reload } = useLoad(load);

  return (
    <div className="app-card w-full max-w-3xl space-y-6 p-6 shadow-sm">
      <div className="space-y-1">
        <h1 className="app-title text-xl font-semibold">{t("serverKeys.title")}</h1>
        <p className="app-text-muted text-sm">{t("serverKeys.intro")}</p>
      </div>
      {state.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} /> : null}
      {state.status === "loaded" ? (
        <>
          {!state.value.overview.available ? (
            <StatusMessage tone="info" title={t("serverKeys.offTitle")}>
              <p>{t("serverKeys.offBody", { reason: state.value.overview.offReason ?? "" })}</p>
            </StatusMessage>
          ) : null}
          <section className="space-y-3">
            <h2 className={FORM_SECTION_HEADING_CLASS}>{t("serverKeys.keysTitle")}</h2>
            {state.value.overview.keys.length === 0 ? <p className="app-text-muted text-sm">{t("serverKeys.noKeys")}</p> : null}
            <ul className={FORM_DIVIDED_LIST_CLASS}>
              {state.value.overview.keys.map((key) => (
                <KeyRow key={key.keyId} serverKey={key} onChanged={reload} />
              ))}
            </ul>
            {state.value.overview.available ? <KeyForm onAdded={reload} /> : null}
          </section>
          <section className="space-y-3">
            <h2 className={FORM_SECTION_HEADING_CLASS}>{t("serverKeys.grantsTitle")}</h2>
            {state.value.overview.grants.length === 0 ? <p className="app-text-muted text-sm">{t("serverKeys.noGrants")}</p> : null}
            <ul className={FORM_DIVIDED_LIST_CLASS}>
              {state.value.overview.grants.map((grant) => (
                <GrantRow key={grant.grantId} grant={grant} onChanged={reload} />
              ))}
            </ul>
            {state.value.overview.available ? (
              <GrantForm
                accounts={state.value.accounts}
                routes={state.value.overview.keys.filter((key) => key.state === "active").map((key) => key.routeId)}
                onIssued={reload}
              />
            ) : null}
          </section>
        </>
      ) : null}
    </div>
  );
}

function KeyRow({ serverKey, onChanged }: { serverKey: ServerKey; onChanged: () => void }) {
  const { t, i18n } = useTranslation();
  const { state, submit } = useSubmission();
  const [confirming, setConfirming] = useState<"hostPays" | "revoke" | null>(null);
  const revoked = serverKey.state === "revoked";
  return (
    <li className="space-y-2 py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">
            {serverKey.routeId} <span className="app-text-muted font-normal">· {serverKey.api}</span>
          </p>
          <p className="app-text-muted truncate text-xs">
            {t("serverKeys.keyDetails", {
              hint: serverKey.hint,
              models: serverKey.models.length,
              time: formatDateTime(serverKey.addedAt, i18n.language),
            })}
          </p>
          <Chip className="mt-1">
            {revoked ? t("serverKeys.revoked") : serverKey.trialAllowed ? t("serverKeys.trialAllowed") : t("serverKeys.standardOnly")}
          </Chip>
          {!revoked && serverKey.hostPaysAllowed ? <Chip className="ml-1 mt-1">{t("serverKeys.hostPaysAllowed")}</Chip> : null}
        </div>
        {!revoked ? (
          <div className="flex shrink-0 gap-2">
          <AppButton
            size="sm"
            disabled={state.status === "submitting"}
            onClick={() => {
              if (!serverKey.hostPaysAllowed) {
                setConfirming("hostPays");
                return;
              }
              submit(async () => {
                await changeServerKey(serverKey.keyId, { trialAllowed: serverKey.trialAllowed, hostPaysAllowed: false });
                onChanged();
              });
            }}
          >
            {serverKey.hostPaysAllowed ? t("serverKeys.stopHostPays") : t("serverKeys.startHostPays")}
          </AppButton>
          <AppButton
            size="sm"
            variant="danger"
            disabled={state.status === "submitting"}
            onClick={() => {
              setConfirming("revoke");
            }}
          >
            {t("serverKeys.revokeKey")}
          </AppButton>
          </div>
        ) : null}
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      {confirming === "hostPays" ? (
        <ConfirmAction
          title={t("serverKeys.startHostPays")}
          confirmLabel={t("serverKeys.startHostPays")}
          onConfirm={async () => {
            await changeServerKey(serverKey.keyId, { trialAllowed: serverKey.trialAllowed, hostPaysAllowed: true });
            onChanged();
          }}
          onClose={() => { setConfirming(null); }}
        >
          <p>{t("serverKeys.hostPaysHelp")}</p>
        </ConfirmAction>
      ) : null}
      {confirming === "revoke" ? (
        <ConfirmAction
          title={t("serverKeys.revokeKey")}
          confirmLabel={t("serverKeys.revokeKey")}
          tone="danger"
          onConfirm={async () => {
            await revokeServerKey(serverKey.keyId);
            onChanged();
          }}
          onClose={() => { setConfirming(null); }}
        >
          <p>{t("serverKeys.revokeKeyConfirm")}</p>
        </ConfirmAction>
      ) : null}
    </li>
  );
}
