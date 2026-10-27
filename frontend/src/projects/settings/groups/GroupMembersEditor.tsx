import { useState } from "react";
import { useTranslation } from "react-i18next";
import { addGroupMember, removeGroupMember, type GroupPerson, type GroupWithMembers } from "../../../api/groupsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import EmptyState from "../../../ui/feedback/EmptyState";
import Field from "../../../ui/forms/Field";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";

interface GroupMembersEditorProps {
  group: GroupWithMembers;
  /** The people who may be put into the group: a project's members, or every account. */
  candidates: readonly GroupPerson[];
  onChanged: () => void;
}

/** Who is in one group, opened in place: put people in and take them out (F18). */
export default function GroupMembersEditor({ group, candidates, onChanged }: GroupMembersEditorProps) {
  const { t } = useTranslation();
  const [userId, setUserId] = useState("");
  const { state, submit } = useSubmission();
  const pending = state.status === "submitting";
  const addable = candidates.filter((person) => !group.members.some((member) => member.userId === person.userId));
  const chosen = addable.some((person) => person.userId === userId) ? userId : "";
  const change = (action: () => Promise<void>) => {
    submit(async () => {
      await action();
      setUserId("");
      onChanged();
    });
  };

  return (
    <div className="app-card-muted space-y-2 rounded p-3 text-sm">
      {group.members.length === 0 ? (
        <EmptyState>{t("projects.settings.groups.noMembers")}</EmptyState>
      ) : (
        <ul className="space-y-1">
          {group.members.map((member) => (
            <li key={member.userId} className="flex items-center justify-between gap-2">
              <span>{member.displayName}</span>
              <AppButton variant="ghost" size="xs" disabled={pending} onClick={() => { change(() => removeGroupMember(group.groupId, member.userId)); }}>
                {t("projects.settings.groups.takeOut", { name: member.displayName })}
              </AppButton>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-end gap-2">
        <Field label={t("projects.settings.groups.putIn", { group: group.name })}>
          {(control) => (
            <select {...control} className={FORM_COMPACT_CONTROL_CLASS} value={chosen} onChange={(event) => { setUserId(event.target.value); }}>
              <option value="">{addable.length === 0 ? t("projects.settings.groups.nobodyToAdd") : t("projects.settings.groups.choosePerson")}</option>
              {addable.map((person) => <option key={person.userId} value={person.userId}>{person.displayName}</option>)}
            </select>
          )}
        </Field>
        <AppButton variant="secondary" size="sm" disabled={chosen === "" || pending} onClick={() => { change(() => addGroupMember(group.groupId, chosen)); }}>
          {t("projects.settings.groups.add")}
        </AppButton>
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </div>
  );
}
