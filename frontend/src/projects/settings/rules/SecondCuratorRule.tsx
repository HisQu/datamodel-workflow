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
  /** The row new projects start with, marked among the choices; omitted where none is marked. */
  defaultRule?: MergeRule;
  /** Omitted: shown read-only. */
  onChange?: (rule: MergeRule) => void;
}

/**
 * One own-change row of the merge rules (ADR-0028-D3), such as "Changes to tools and skills with
 * code: Members merge their own alone" (ADR-0028 amendment of 14 Dec). The stored rule has a value for authors in the project's Administrators and one
 * for every other author: one choice sets both while they agree, and each shows on its own only
 * when they differ (revision 2's PV-1). Unequal values are never merged silently.
 */
export default function SecondCuratorRule({
  label: name,
  explanation,
  rule,
  defaultRule,
  onChange,
}: SecondCuratorRuleProps) {
  const { t } = useTranslation();
  if (rule.contributor === rule.projectAdministrator) {
    return (
      <Choice
        label={name}
        explanation={explanation}
        value={rule.contributor}
        marked={defaultRule?.contributor}
        onChange={
          onChange &&
          ((value) => {
            onChange({ contributor: value, projectAdministrator: value });
          })
        }
      />
    );
  }
  return (
    <FieldGroup legend={name} explanation={explanation} className="space-y-1">
      <Choice
        label={systemGroupName(t, "project_administrators")}
        value={rule.projectAdministrator}
        marked={defaultRule?.projectAdministrator}
        onChange={
          onChange &&
          ((value) => {
            onChange({ ...rule, projectAdministrator: value });
          })
        }
      />
      <Choice
        label={t("projects.settings.rules.otherAuthors")}
        value={rule.contributor}
        marked={defaultRule?.contributor}
        onChange={
          onChange &&
          ((value) => {
            onChange({ ...rule, contributor: value });
          })
        }
      />
    </FieldGroup>
  );
}

interface ChoiceProps {
  label: string;
  explanation?: string;
  value: SelfMerge;
  /** The choice new projects start with, named as the default. */
  marked: SelfMerge | undefined;
  onChange: ((value: SelfMerge) => void) | undefined;
}

function Choice({ label, explanation, value, marked, onChange }: ChoiceProps) {
  const { t } = useTranslation();
  const word = (choice: SelfMerge) => {
    const sentence = t(`projects.settings.secondCurator.${choice}`);
    return choice === marked ? t("projects.settings.rules.defaultChoice", { choice: sentence }) : sentence;
  };
  return (
    <Field label={label} explanation={explanation} layout="inline">
      {(control) =>
        onChange === undefined ? (
          <span id={control.id} className="font-semibold">
            {word(value)}
          </span>
        ) : (
          <select
            {...control}
            className={`${FORM_COMPACT_CONTROL_CLASS} max-w-full`}
            value={value}
            onChange={(event) => {
              onChange(event.target.value as SelfMerge);
            }}
          >
            {SELF_MERGE_VALUES.map((choice) => (
              <option key={choice} value={choice}>
                {word(choice)}
              </option>
            ))}
          </select>
        )
      }
    </Field>
  );
}
