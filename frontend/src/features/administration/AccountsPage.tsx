import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listAccounts, listPendingAccounts } from "../../api/accountAdministrationApi";
import { readAccessList } from "../../api/access/accessApi";
import { listInvitations } from "../../api/invitationsApi";
import { groupNamer, RequestsToDecide } from "../access";
import { useLoad } from "../../shared/loading/useLoad";
import AppButton from "../../ui/buttons/AppButton";
import LoadStatus from "../../ui/feedback/LoadStatus";
import AccountsTable from "./accounts/AccountsTable";
import InvitePeopleDialog from "./accounts/InvitePeopleDialog";
import PendingAccounts from "./accounts/PendingAccounts";
import PendingInvitations from "./accounts/PendingInvitations";

/**
 * `/administration/accounts` (web-app.md WA-8, F133, R3-4): inviting people into groups, the
 * accounts that wait and for what, the invitations nobody accepted yet, and every account with
 * its groups, changed in place. A list with nothing in it isn't shown.
 */
export default function AccountsPage() {
  const { t } = useTranslation();
  const [inviting, setInviting] = useState(false);
  const loadPending = useCallback((signal: AbortSignal) => listPendingAccounts(signal), []);
  const { state: pending, reload: reloadPending, refresh: refreshPending } = useLoad(loadPending);
  const loadInvitations = useCallback((signal: AbortSignal) => listInvitations(signal), []);
  const { state: invitations, reload: reloadInvitations, refresh: refreshInvitations } = useLoad(loadInvitations);
  const loadAccounts = useCallback((signal: AbortSignal) => listAccounts(signal), []);
  const { state: accounts, reload: reloadAccounts, refresh: refreshAccounts } = useLoad(loadAccounts);
  const loadGroups = useCallback((signal: AbortSignal) => readAccessList(null, signal), []);
  const { state: groups, reload: reloadGroups, refresh: refreshGroups } = useLoad(loadGroups);
  const waiting = invitations.status === "loaded" ? invitations.value.filter((invitation) => invitation.state === "pending") : [];
  return (
    <div className="w-full max-w-4xl space-y-4">
      <div className="flex justify-end">
        <AppButton variant="primary" size="sm" onClick={() => { setInviting(true); }}>{t("access.invite.people")}</AppButton>
      </div>
      {inviting ? <InvitePeopleDialog onInvited={refreshInvitations} onClose={() => { setInviting(false); }} /> : null}
      <RequestsToDecide projectId={null} onGranted={() => { refreshGroups(); refreshAccounts(); }} />
      <LoadStatus state={pending} loadingLabel={t("common.loading")} onRetry={reloadPending} />
      {pending.status === "loaded" && pending.value.length > 0 ? (
        <PendingAccounts accounts={pending.value} onDecided={() => { refreshPending(); refreshAccounts(); refreshGroups(); }} />
      ) : null}
      <LoadStatus state={invitations} loadingLabel={t("common.loading")} onRetry={reloadInvitations} />
      {waiting.length > 0 ? <PendingInvitations invitations={waiting} onRevoked={refreshInvitations} /> : null}
      <LoadStatus state={accounts} loadingLabel={t("common.loading")} onRetry={reloadAccounts} />
      <LoadStatus state={groups} loadingLabel={t("common.loading")} onRetry={reloadGroups} />
      {accounts.status === "loaded" && groups.status === "loaded" ? (
        <AccountsTable accounts={accounts.value} groups={groups.value.groups.filter((group) => group.system !== "everyone")} namer={groupNamer(t, groups.value)}
          onChanged={() => { refreshGroups(); refreshAccounts(); }} />
      ) : null}
    </div>
  );
}
