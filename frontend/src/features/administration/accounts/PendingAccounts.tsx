import { useTranslation } from "react-i18next";
import { approveAccount, rejectAccount, type Account, type PendingAccount } from "../../../api/accountAdministrationApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Section from "../../../ui/forms/Section";
import { offerLine } from "./offerWords";

/**
 * Accounts that are not active yet, each saying plainly what it waits for and, if it came from
 * an invitation, who invited whom into what (F133). Approving is offered only where the
 * administrator is what it waits for, as the server says.
 */
export default function PendingAccounts({ accounts, onDecided }: { accounts: readonly PendingAccount[]; onDecided: () => void }) {
  const { t } = useTranslation();
  return (
    <Section title={t("accountApprovals.title")}>
      <ul className="app-divide-y text-sm">
        {accounts.map((account) => <PendingAccountRow key={account.userId} account={account} onDecided={onDecided} />)}
      </ul>
    </Section>
  );
}

function PendingAccountRow({ account, onDecided }: { account: PendingAccount; onDecided: () => void }) {
  const { t, i18n } = useTranslation();
  const { state, submit } = useSubmission();
  const decide = (decision: (userId: string) => Promise<Account>) => {
    submit(async () => {
      await decision(account.userId);
      onDecided();
    });
  };
  return (
    <li className="space-y-1 py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 space-y-0.5">
          <p className="truncate font-semibold">{account.displayName}</p>
          <p className="app-text-muted truncate text-xs">{account.email}</p>
          <p className="text-xs">{t(`accountApprovals.waitsFor.${account.waitsFor}`)}</p>
          <p className="app-text-muted text-xs">
            {account.invitation === null
              ? t("accountApprovals.registeredAt", { time: formatDateTime(account.registeredAt, i18n.language) })
              : offerLine(t, account.invitation)}
          </p>
        </div>
        <div className="flex shrink-0 gap-2">
          {account.waitsFor === "approval" ? (
            <AppButton size="sm" variant="primary" disabled={state.status === "submitting"} onClick={() => { decide(approveAccount); }}>
              {t("accountApprovals.approve")}
            </AppButton>
          ) : null}
          <AppButton size="sm" variant="danger" disabled={state.status === "submitting"} onClick={() => { decide(rejectAccount); }}>
            {t("accountApprovals.reject")}
          </AppButton>
        </div>
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </li>
  );
}
