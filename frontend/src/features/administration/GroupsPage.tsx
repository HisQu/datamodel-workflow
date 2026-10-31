import { useCallback, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { listAccounts } from "../../api/accountAdministrationApi";
import { changeGroup, createInstallationGroup, deleteGroup, listInstallationGroups, type GroupPerson, type GroupWithMembers } from "../../api/groupsApi";
import { readInstallationSettings } from "../../api/settingsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import GroupMembersEditor from "../../projects/settings/groups/GroupMembersEditor";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import Chip from "../../ui/feedback/Chip";
import EmptyState from "../../ui/feedback/EmptyState";
import LoadStatus from "../../ui/feedback/LoadStatus";
import Field from "../../ui/forms/Field";
import Section from "../../ui/forms/Section";
import ConfirmAction from "../../ui/overlays/ConfirmAction";
import { FORM_COMPACT_CONTROL_CLASS } from "../../ui/styles/formStyles";
import { groupTree, type PlacedGroup } from "./groupTree";

/**
 * `/administration/groups` (F18, built provisionally, awaiting acceptance): the
 * installation's groups, as GitHub's nested teams. A group may sit inside another; its
 * members count as members of the groups around it. Projects then give groups roles in their
 * own settings. Everything here opens in place.
 */
export default function GroupsPage() {
  const { t } = useTranslation();
  const loadGroups = useCallback((signal: AbortSignal) => listInstallationGroups(signal), []);
  const { state: groups, reload, refresh } = useLoad(loadGroups);
  const loadAccounts = useCallback((signal: AbortSignal) => listAccounts(signal), []);
  const { state: accounts } = useLoad(loadAccounts);
  const loadSettings = useCallback((signal: AbortSignal) => readInstallationSettings(signal), []);
  const { state: settings } = useLoad(loadSettings);
  const people: readonly GroupPerson[] = accounts.status === "loaded"
    ? accounts.value.filter((account) => account.state === "active").map((account) => ({ userId: account.userId, displayName: account.displayName }))
    : [];

  if (groups.status !== "loaded") return <LoadStatus state={groups} loadingLabel={t("common.loading")} onRetry={reload} />;
  const placed = groupTree(groups.value);
  const defaults = new Set(settings.status === "loaded" ? settings.value.at(-1)?.settings.newAccountGroups : []);
  return (
    <div className="max-w-4xl space-y-6">
      <Section title={t("administration.groups.title")}>
        {placed.length === 0 ? <EmptyState>{t("administration.groups.none")}</EmptyState> : (
          <ul className="app-divide-y text-sm">
            {placed.map((entry) => <GroupLine key={entry.group.groupId} entry={entry} all={groups.value} people={people} newAccountsJoin={defaults.has(entry.group.groupId)} onChanged={refresh} />)}
          </ul>
        )}
        <NewGroupForm groups={groups.value} onCreated={refresh} />
      </Section>
    </div>
  );
}

function GroupLine({ entry, all, people, newAccountsJoin, onChanged }: { entry: PlacedGroup<GroupWithMembers>; all: readonly GroupWithMembers[]; people: readonly GroupPerson[]; newAccountsJoin: boolean; onChanged: () => void }) {
  const { t } = useTranslation();
  const { group, depth } = entry;
  const [open, setOpen] = useState<"members" | "change" | "delete" | null>(null);
  const toggle = (what: "members" | "change") => { setOpen(open === what ? null : what); };
  return (
    <li className="space-y-2 py-2" style={{ paddingInlineStart: `${depth * 1.5}rem` }}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex flex-wrap items-center gap-2">
          <span className="font-semibold">{group.name}</span>
          <span className="app-text-muted text-xs">{t("administration.groups.memberCount", { count: group.members.length })}</span>
          {newAccountsJoin ? <Chip tone="info">{t("administration.groups.newAccountsJoin")}</Chip> : null}
        </p>
        <div className="flex gap-1">
          <AppButton variant="ghost" size="sm" aria-expanded={open === "members"} onClick={() => { toggle("members"); }}>{t("administration.groups.members")}</AppButton>
          <AppButton variant="ghost" size="sm" aria-expanded={open === "change"} onClick={() => { toggle("change"); }}>{t("administration.groups.change")}</AppButton>
          <AppButton variant="ghost" size="sm" onClick={() => { setOpen("delete"); }}>{t("administration.groups.delete")}</AppButton>
        </div>
      </div>
      {open === "members" ? <GroupMembersEditor group={group} candidates={people} onChanged={onChanged} /> : null}
      {open === "change" ? <ChangeGroupForm group={group} all={all} onChanged={() => { setOpen(null); onChanged(); }} /> : null}
      {open === "delete" ? (
        <ConfirmAction
          title={t("administration.groups.deleteTitle", { name: group.name })}
          confirmLabel={t("administration.groups.delete")}
          tone="danger"
          onConfirm={async () => { await deleteGroup(group.groupId); onChanged(); }}
          onClose={() => { setOpen(null); }}
        >
          <p>{t("administration.groups.deleteExplained")}</p>
        </ConfirmAction>
      ) : null}
    </li>
  );
}

function ChangeGroupForm({ group, all, onChanged }: { group: GroupWithMembers; all: readonly GroupWithMembers[]; onChanged: () => void }) {
  const { t } = useTranslation();
  const [name, setName] = useState(group.name);
  const [parentId, setParentId] = useState(group.parentId ?? "");
  const { state, submit } = useSubmission();
  const save = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      await changeGroup(group.groupId, name.trim(), parentId === "" ? null : parentId);
      onChanged();
    });
  };
  return (
    <form onSubmit={save} className="app-card-muted flex flex-wrap items-end gap-2 rounded p-3">
      <Field label={t("administration.groups.name")}>
        {(control) => <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={name} onChange={(event) => { setName(event.target.value); }} />}
      </Field>
      <ParentField value={parentId} groups={all} onChange={setParentId} />
      <AppButton type="submit" variant="primary" size="sm" disabled={name.trim() === "" || state.status === "submitting"}>{t("administration.groups.save")}</AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </form>
  );
}

function NewGroupForm({ groups, onCreated }: { groups: readonly GroupWithMembers[]; onCreated: () => void }) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const [parentId, setParentId] = useState("");
  const { state, submit } = useSubmission();
  const create = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      await createInstallationGroup(name.trim(), parentId === "" ? null : parentId);
      setName("");
      onCreated();
    });
  };
  return (
    <form onSubmit={create} className="flex flex-wrap items-end gap-2">
      <Field label={t("administration.groups.newGroup")}>
        {(control) => <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={name} onChange={(event) => { setName(event.target.value); }} />}
      </Field>
      <ParentField value={parentId} groups={groups} onChange={setParentId} />
      <AppButton type="submit" variant="secondary" size="sm" disabled={name.trim() === "" || state.status === "submitting"}>{t("administration.groups.create")}</AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </form>
  );
}

/** Where a group sits; the server refuses a group inside itself or a group it contains. */
function ParentField({ value, groups, onChange }: { value: string; groups: readonly GroupWithMembers[]; onChange: (parentId: string) => void }) {
  const { t } = useTranslation();
  const placed = groupTree(groups);
  return (
    <Field label={t("administration.groups.inside")}>
      {(control) => (
        <select {...control} className={FORM_COMPACT_CONTROL_CLASS} value={value} onChange={(event) => { onChange(event.target.value); }}>
          <option value="">{t("administration.groups.atTop")}</option>
          {placed.map((entry) => (
            <option key={entry.group.groupId} value={entry.group.groupId}>{`${"– ".repeat(entry.depth)}${entry.group.name}`}</option>
          ))}
        </select>
      )}
    </Field>
  );
}
