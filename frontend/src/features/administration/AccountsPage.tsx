import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readRegistrationStatus } from "../../api/accountsApi";
import {
  approveAccount,
  listAccounts,
  listPendingAccounts,
  rejectAccount,
  type PendingAccount,
} from "../../api/accountAdministrationApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import Chip from "../../ui/feedback/Chip";
import EmptyState from "../../ui/feedback/EmptyState";
import LoadStatus from "../../ui/feedback/LoadStatus";
import Section from "../../ui/forms/Section";
import InvitationForm from "../../projects/settings/members/InvitationForm";

/**
 * `/administration/accounts`: inviting someone to DMW, an installation job
 * (web-app.md WA-8), registrations waiting for a decision (Q-36), and all existing accounts. An
 * unconfirmed email must be verified before approval, unless the server sends no mail: then
 * nobody can verify and the administrator approves it as it is.
 */
export default function AccountsPage() {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listPendingAccounts(signal), []);
  const { state, reload } = useLoad(load);
  const loadAccounts = useCallback((signal: AbortSignal) => listAccounts(signal), []);
  const { state: accounts, reload: reloadAccounts, refresh: refreshAccounts } = useLoad(loadAccounts);
  const onDecided = () => { reload(); refreshAccounts(); };
  const loadRegistrationStatus = useCallback((signal: AbortSignal) => readRegistrationStatus(signal), []);
  const { state: registrationStatus } = useLoad(loadRegistrationStatus);
  const approvesUnverified = registrationStatus.status === "loaded" && !registrationStatus.value.emailDelivery;

  return (
    <div className="w-full max-w-2xl space-y-4">
    <InvitationForm />
    <div className="app-card w-full space-y-4 p-6 shadow-sm">
      <h1 className="app-title text-xl font-semibold">{t("accountApprovals.title")}</h1>
      <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />
      {state.status === "loaded" && state.value.length === 0 ? (
        <p className="app-text-muted text-sm">{t("accountApprovals.empty")}</p>
      ) : null}
      {state.status === "loaded" && state.value.length > 0 ? (
        <ul className="app-divide-y">
          {state.value.map((account) => (
            <PendingAccountRow
              key={account.userId}
              account={account}
              approvesUnverified={approvesUnverified}
              onDecided={onDecided}
            />
          ))}
        </ul>
      ) : null}
    </div>
    <Section title={t("administration.accounts.title")}>
      <LoadStatus state={accounts} loadingLabel={t("common.loading")} onRetry={reloadAccounts} />
      {accounts.status === "loaded" && (accounts.value.length === 0 ? (
        <EmptyState>{t("administration.accounts.empty")}</EmptyState>
      ) : (
        <ul className="app-divide-y text-sm">
          {[...accounts.value].sort((left, right) => left.displayName.localeCompare(right.displayName, i18n.language)).map((account) => (
            <li key={account.userId} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div className="min-w-0">
                <p className="truncate font-semibold">{account.displayName}</p>
                <p className="app-text-muted truncate text-xs">{account.email}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Chip>{account.invited ? t("administration.accounts.historyOnly") : t(`administration.accounts.states.${account.state}`)}</Chip>
                <Chip>{t(`profile.accountRoles.${account.accountRole}`)}</Chip>
              </div>
            </li>
          ))}
        </ul>
      ))}
    </Section>
    </div>
  );
}

function PendingAccountRow({
  account,
  approvesUnverified,
  onDecided,
}: {
  account: PendingAccount;
  approvesUnverified: boolean;
  onDecided: () => void;
}) {
  const { t, i18n } = useTranslation();
  const { state, submit } = useSubmission();
  const decide = (decision: (userId: string) => Promise<PendingAccount>) => {
    submit(async () => {
      await decision(account.userId);
      onDecided();
    });
  };

  return (
    <li className="space-y-2 py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">{account.displayName}</p>
          <p className="app-text-muted truncate text-xs">
            {account.email}, {t("accountApprovals.registeredAt", { time: formatDateTime(account.registeredAt, i18n.language) })}
          </p>
          <Chip className="mt-1">
            {account.state === "pending_approval" ? t("accountApprovals.emailConfirmed") : t("accountApprovals.emailNotConfirmed")}
          </Chip>
        </div>
        <div className="flex shrink-0 gap-2">
          <AppButton
            size="sm"
            variant="primary"
            disabled={state.status === "submitting" || (account.state !== "pending_approval" && !approvesUnverified)}
            onClick={() => {
              decide(approveAccount);
            }}
          >
            {t("accountApprovals.approve")}
          </AppButton>
          <AppButton
            size="sm"
            variant="danger"
            disabled={state.status === "submitting"}
            onClick={() => {
              decide(rejectAccount);
            }}
          >
            {t("accountApprovals.reject")}
          </AppButton>
        </div>
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </li>
  );
}
