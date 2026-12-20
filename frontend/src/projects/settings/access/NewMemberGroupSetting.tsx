import { useTranslation } from "react-i18next";
import type { AccessList } from "../../../api/access/accessModel";
import type { Decision } from "../../../api/access/decisions";
import { changeProjectRules, type ProjectRules } from "../../../api/settingsApi";
import { newMemberGroupId, type GroupNamer } from "../../../features/access";
import Field from "../../../ui/forms/Field";
import ReasonedChangeForm from "../../../ui/forms/ReasonedChangeForm";
import Section from "../../../ui/forms/Section";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";

interface NewMemberGroupSettingProps {
  projectId: string;
  rules: ProjectRules;
  list: AccessList;
  namer: GroupNamer;
  /** The project's decision on changing its rules. */
  changing: Decision;
  onChanged: () => void;
}

/**
 * The project's rule `new_member_group` (Johannes, 17 Nov 09:07: "those should be comfigurable
 * by the project, i mean join links being reader by default makese sense b4 any adjustments"):
 * the group a new join link and Add people start at, one of the project's own groups; its
 * Readers until the project chooses another. Choosing Readers again stores no group, so the
 * rule reads as it did before anyone changed it. Changing it needs a reason (accounts.md ST-1).
 */
export default function NewMemberGroupSetting({
  projectId,
  rules,
  list,
  namer,
  changing,
  onChanged,
}: NewMemberGroupSettingProps) {
  const { t } = useTranslation();
  const own = list.groups.filter((group) => group.projectId === projectId);
  return (
    <Section title={t("access.newMembers.title")} hint={t("access.newMembers.hint")}>
      <ReasonedChangeForm
        value={rules}
        requires={changing}
        onSave={async (draft, reason) => {
          await changeProjectRules(projectId, draft, reason);
          onChanged();
        }}
      >
        {(value, onChange) => {
          const groupId = newMemberGroupId(own, value.newMemberGroup) ?? "";
          return (
            <Field label={t("access.newMembers.join")} layout="inline">
              {(control) =>
                onChange === undefined ? (
                  <span id={control.id} className="font-semibold">
                    {groupId === "" ? "" : namer.name(groupId)}
                  </span>
                ) : (
                  <select
                    {...control}
                    className={`${FORM_COMPACT_CONTROL_CLASS} max-w-xs`}
                    value={groupId}
                    onChange={(event) => {
                      const chosen = own.find((group) => group.groupId === event.target.value);
                      onChange({
                        ...value,
                        newMemberGroup: chosen === undefined || chosen.system === "readers" ? null : chosen.groupId,
                      });
                    }}
                  >
                    {own.map((group) => (
                      <option key={group.groupId} value={group.groupId}>
                        {namer.name(group.groupId)}
                      </option>
                    ))}
                  </select>
                )
              }
            </Field>
          );
        }}
      </ReasonedChangeForm>
    </Section>
  );
}
