import { useTranslation } from "react-i18next";
import { SELF_MERGE_VALUES, type MergeRule, type SelfMerge } from "../../../api/settingsApi";
import { systemGroupName } from "../../../features/access";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";

interface SecondCuratorRuleProps {
  /** What the rule asks, as the Rules tab names it. */
  label: string;
  /** Which changes the row covers, on hover or focus beside its name. */
  explanation: string;
  /** One own-change row of the merge rules. */
  rule: MergeRule;
  /** Omitted: shown read-only. */
  onChange?: (rule: MergeRule) => void;
}

/**
 * One own-change row of the merge rules (ADR-0028-D3), such as "Changes to tools and skills with
 * code: Members merge their own alone" (ADR-0028 amendment of 14 Dec). The stored rule has a value for authors in the project's Administrators and one
 * for every other author: one choice sets both while they agree, and each shows on its own only
 * when they differ (revision 2's PV-1). Unequal values are never merged silently.
 */
export default function SecondCuratorRule({ label: name, explanation, rule, onChange }: SecondCuratorRuleProps) {
  const { t } = useTranslation();
  if (rule.contributor === rule.projectAdministrator) {
    return <Choice label={name} explanation={explanation} value={rule.contributor} onChange={onChange && ((value) => { onChange({ contributor: value, projectAdministrator: value }); })} />;
  }
  return (
    <FieldGroup legend={name} explanation={explanation} className="space-y-1">
      <Choice label={systemGroupName(t, "project_administrators")} value={rule.projectAdministrator}
        onChange={onChange && ((value) => { onChange({ ...rule, projectAdministrator: value }); })} />
      <Choice label={t("projects.settings.rules.otherAuthors")} value={rule.contributor}
        onChange={onChange && ((value) => { onChange({ ...rule, contributor: value }); })} />
    </FieldGroup>
  );
}

interface ChoiceProps {
  label: string;
  explanation?: string;
  value: SelfMerge;
  onChange: ((value: SelfMerge) => void) | undefined;
}

function Choice({ label, explanation, value, onChange }: ChoiceProps) {
  const { t } = useTranslation();
  const word = (choice: SelfMerge) => t(`projects.settings.secondCurator.${choice}`);
  return (
    <Field label={label} explanation={explanation} layout="inline">
      {(control) =>
        onChange === undefined ? (
          <span id={control.id} className="font-semibold">{word(value)}</span>
        ) : (
          <select {...control} className={`${FORM_COMPACT_CONTROL_CLASS} max-w-xs`} value={value}
            onChange={(event) => { onChange(event.target.value as SelfMerge); }}>
            {SELF_MERGE_VALUES.map((choice) => <option key={choice} value={choice}>{word(choice)}</option>)}
          </select>
        )
      }
    </Field>
  );
}
