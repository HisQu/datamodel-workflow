import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { ListedAccount } from "../../../api/accountAdministrationApi";
import { addGroupMember, removeGroupMember } from "../../../api/access/accessApi";
import type { ListedGroup } from "../../../api/access/accessModel";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { GroupNamer } from "../../access/model/groupNames";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { accountStatus } from "./accountStatus";
import Chip from "../../../ui/feedback/Chip";
import EmptyState from "../../../ui/feedback/EmptyState";
import Field from "../../../ui/forms/Field";
import Section from "../../../ui/forms/Section";
import { FORM_COMPACT_CONTROL_CLASS, FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";

interface AccountsTableProps {
  accounts: readonly ListedAccount[];
  /** The installation's groups people are put into: every one but Everyone. */
  groups: readonly ListedGroup[];
  namer: GroupNamer;
  onChanged: () => void;
}

/**
 * Every account of the installation in one table, sorted by name: its state (what a pending
 * one waits for) and account role, and the installation groups it is in, which an
 * administrator changes in place (F133, as GitHub's organisation people list). Passwordless
 * historical actors show as history only.
 */
export default function AccountsTable({ accounts, groups, namer, onChanged }: AccountsTableProps) {
  const { t, i18n } = useTranslation();
  const [filter, setFilter] = useState("");
  const wanted = filter.trim().toLocaleLowerCase();
  const shown = [...accounts]
    .filter((account) => wanted === "" || account.displayName.toLocaleLowerCase().includes(wanted) || account.email.toLocaleLowerCase().includes(wanted))
    .sort((left, right) => left.displayName.localeCompare(right.displayName, i18n.language));
  return (
    <Section title={t("administration.accounts.title")}>
      <Field label={t("administration.accounts.filter")} labelHidden={true}>
        {(control) => (
          <input {...control} type="search" className={FORM_CONTROL_CLASS} placeholder={t("administration.accounts.filter")} value={filter} onChange={(event) => { setFilter(event.target.value); }} />
        )}
      </Field>
      {shown.length === 0 ? <EmptyState>{t("administration.accounts.empty")}</EmptyState> : (
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="app-text-muted text-xs">
              <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.person")}</th>
              <th scope="col" className="py-1 pr-3 font-semibold">{t("administration.accounts.state")}</th>
              <th scope="col" className="py-1 font-semibold">{t("administration.groups.title")}</th>
            </tr>
          </thead>
          <tbody className="app-divide-y">
            {shown.map((account) => <AccountRow key={account.userId} account={account} groups={groups} namer={namer} onChanged={onChanged} />)}
          </tbody>
        </table>
      )}
    </Section>
  );
}

interface AccountRowProps {
  account: ListedAccount;
  groups: readonly ListedGroup[];
  namer: GroupNamer;
  onChanged: () => void;
}

function AccountRow({ account, groups, namer, onChanged }: AccountRowProps) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const [adding, setAdding] = useState("");
  const isIn = (group: ListedGroup) => group.memberIds.includes(account.userId);
  const pathName = (group: ListedGroup) => namer.path(pathOf(group, groups));
  const joined = groups.filter(isIn);
  const others = groups.filter((group) => !isIn(group));
  const change = (work: () => Promise<void>) => {
    submit(async () => { await work(); setAdding(""); onChanged(); });
  };
  const active = account.state === "active" && !account.invited;
  return (
    <tr className="align-top">
      <td className="py-2 pr-3">
        <p className="font-semibold">{account.displayName}</p>
        <p className="app-text-muted break-all text-xs">{account.email}</p>
      </td>
      <td className="py-2 pr-3">
        <div className="flex flex-wrap gap-1">
          <Chip>{account.invited ? t("administration.accounts.historyOnly") : accountStatus(t, account.state, account.waitsFor)}</Chip>
          {account.accountRole === "administrator" ? <Chip>{t("profile.accountRoles.administrator")}</Chip> : null}
        </div>
      </td>
      <td className="py-2">
        <div className="flex flex-wrap items-center gap-1">
          {joined.map((group) => (
            <span key={group.groupId} className="inline-flex items-center gap-0.5">
              <Chip>{pathName(group)}</Chip>
              {active ? (
                <AppButton variant="ghost" size="sm" disabled={state.status === "submitting"} aria-label={t("administration.accounts.takeOut", { group: namer.name(group.groupId) })}
                  onClick={() => { change(() => removeGroupMember(group.groupId, account.userId)); }}>×</AppButton>
              ) : null}
            </span>
          ))}
          {active && others.length > 0 ? (
            <Field label={t("administration.accounts.putIn", { name: account.displayName })} labelHidden={true}>
              {(control) => (
                <select {...control} className={FORM_COMPACT_CONTROL_CLASS} value={adding} disabled={state.status === "submitting"}
                  onChange={(event) => {
                    const groupId = event.target.value;
                    setAdding(groupId);
                    if (groupId !== "") change(() => addGroupMember(groupId, account.userId));
                  }}>
                  <option value="">{t("administration.accounts.addToGroup")}</option>
                  {others.map((group) => <option key={group.groupId} value={group.groupId}>{pathName(group)}</option>)}
                </select>
              )}
            </Field>
          ) : null}
        </div>
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      </td>
    </tr>
  );
}

/** The ids from the outermost group around it down to the group itself. */
function pathOf(group: ListedGroup, groups: readonly ListedGroup[]): readonly string[] {
  const byId = new Map(groups.map((listed) => [listed.groupId, listed]));
  const ids = [group.groupId];
  for (let parent = group.parentId === null ? undefined : byId.get(group.parentId); parent !== undefined && !ids.includes(parent.groupId); parent = parent.parentId === null ? undefined : byId.get(parent.parentId)) {
    ids.unshift(parent.groupId);
  }
  return ids;
}
