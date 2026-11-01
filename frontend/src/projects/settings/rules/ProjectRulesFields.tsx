import { useTranslation } from "react-i18next";
import { PROJECT_ROLE_CHOICES, type ProjectRole, type ProjectSummary } from "../../../api/projectsApi";
import { systemGroupName } from "../../../features/access/model/groupNames";
import { STARTER_GROUP_OF_ROLE } from "../../../features/access/model/starterGroups";
import { SELF_MERGE_VALUES, type ProjectRuleName, type ProjectRules, type SelfMerge } from "../../../api/settingsApi";
import HoverHint from "../../../ui/feedback/HoverHint";
import Field from "../../../ui/forms/Field";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { ruleName } from "../settingsTexts";
import LibraryPinningField from "./LibraryPinningField";

/** The merge rule's columns: the author's project role. Readers author nothing. */
const AUTHOR_ROLES = [
  ["contributor", "contributor"],
  ["projectAdministrator", "project_administrator"],
] as const;

interface ProjectRulesFieldsProps {
  rules: ProjectRules;
  /** The projects a library may list as pinning it; omitted for the installation's defaults. */
  pinningChoices?: readonly ProjectSummary[];
  /** Omitted: the rules are shown read-only. */
  onChange?: (rules: ProjectRules) => void;
}

/**
 * A project's rules (accounts.md ST-1): the default group when adding people, who may merge their
 * own change per kind of change and role (ADR-0028), personal skills in shared Threads
 * (J-2), publishing releases to the installation's ResearchSpace (F5, module D applies it),
 * which projects may pin it as a library (JD-2) and whether the installation merges its own
 * system changes (MA-C1, built provisionally). Who may make releases and use the server's keys
 * are group permissions now (Access, GS-2). The project's settings and the installation's
 * defaults for new projects use it.
 */
export default function ProjectRulesFields({ rules, pinningChoices, onChange }: ProjectRulesFieldsProps) {
  const { t } = useTranslation();
  const roleName = (role: ProjectRole) => t(`permissionHistory.roles.${role}`);
  // The rule still stores a role; it is chosen as the starter group that role maps to (GS-5).
  const defaultGroupName = (role: ProjectRole) => systemGroupName(t, STARTER_GROUP_OF_ROLE[role]);
  const selfMergeName = (value: SelfMerge) => t(`projects.settings.selfMerge.${value}`);

  const setMergeValue = (kind: string, role: "contributor" | "projectAdministrator", value: SelfMerge) => {
    const rule = rules.mergeRules[kind];
    if (rule !== undefined) onChange?.({ ...rules, mergeRules: { ...rules.mergeRules, [kind]: { ...rule, [role]: value } } });
  };

  return (
    <div className="space-y-4 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <Field label={ruleName(t, "new_member_role")} layout="inline">
          {(control) =>
            onChange === undefined ? (
              <span id={control.id} className="font-semibold">{defaultGroupName(rules.newMemberRole)}</span>
            ) : (
              <select {...control} className={`${FORM_COMPACT_CONTROL_CLASS} max-w-xs`} value={rules.newMemberRole}
                onChange={(event) => { onChange({ ...rules, newMemberRole: event.target.value as ProjectRole }); }}>
                {PROJECT_ROLE_CHOICES.map((role) => <option key={role} value={role}>{defaultGroupName(role)}</option>)}
              </select>
            )
          }
        </Field>
        <HoverHint name={ruleName(t, "new_member_role")}>{t("projects.settings.rules.newMemberRoleHint")}</HoverHint>
      </div>

      <div className="space-y-1">
        <p className="app-label flex items-center gap-1">
          {ruleName(t, "merge_rules")}
          <HoverHint name={ruleName(t, "merge_rules")}>{t("projects.settings.rules.mergeRulesHint")}</HoverHint>
        </p>
        <table className="w-full text-left">
          <thead>
            <tr className="app-text-muted text-xs">
              <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.rules.kindOfChange")}</th>
              {AUTHOR_ROLES.map(([role, projectRole]) => <th key={role} scope="col" className="py-1 pr-3 font-semibold">{roleName(projectRole)}</th>)}
            </tr>
          </thead>
          <tbody className="app-divide-y">
            {Object.entries(rules.mergeRules).map(([kind, rule]) => (
              <tr key={kind}>
                <th scope="row" className="py-1.5 pr-3 font-normal">{t(`projects.settings.changeKinds.${kind}`)}</th>
                {AUTHOR_ROLES.map(([role, projectRole]) => (
                  <td key={role} className="py-1.5 pr-3">
                    {onChange === undefined ? (
                      selfMergeName(rule[role])
                    ) : (
                      <Field label={t("projects.settings.rules.cellLabel", { kind: t(`projects.settings.changeKinds.${kind}`), role: roleName(projectRole) })} labelHidden={true}>
                        {(control) => (
                          <select {...control} className={FORM_COMPACT_CONTROL_CLASS} value={rule[role]}
                            onChange={(event) => { setMergeValue(kind, role, event.target.value as SelfMerge); }}>
                            {SELF_MERGE_VALUES.map((value) => <option key={value} value={value}>{selfMergeName(value)}</option>)}
                          </select>
                        )}
                      </Field>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ToggleRule name="personal_skills_in_shared_threads" hint="personalSkillsHint" checked={rules.personalSkillsInSharedThreads}
        onChange={onChange && ((on) => { onChange({ ...rules, personalSkillsInSharedThreads: on }); })} />
      <ToggleRule name="publish_to_researchspace" hint="publishToResearchSpaceHint" checked={rules.publishToResearchSpace}
        onChange={onChange && ((on) => { onChange({ ...rules, publishToResearchSpace: on }); })} />

      <ToggleRule name="installation_merges_system_changes" hint="installationMergesSystemChangesHint" checked={rules.installationMergesSystemChanges}
        onChange={onChange && ((on) => { onChange({ ...rules, installationMergesSystemChanges: on }); })} />

      <LibraryPinningField pinningProjects={rules.pinningProjects} choices={pinningChoices}
        onChange={onChange === undefined ? undefined : (pinningProjects) => { onChange({ ...rules, pinningProjects }); }} />
    </div>
  );
}

interface ToggleRuleProps {
  name: ProjectRuleName;
  /** The key under `projects.settings.rules` of what the rule does. */
  hint: string;
  checked: boolean;
  /** Omitted: shown read-only. */
  onChange: ((on: boolean) => void) | undefined;
}

/** A rule that is on or off, with what it does on hover or focus. */
function ToggleRule({ name, hint, checked, onChange }: ToggleRuleProps) {
  const { t } = useTranslation();
  return (
    <div className="flex items-center gap-1">
      <OptionLabel>
        <input type="checkbox" checked={checked} disabled={onChange === undefined} onChange={(event) => { onChange?.(event.target.checked); }} />
        {ruleName(t, name)}
      </OptionLabel>
      <HoverHint name={ruleName(t, name)}>{t(`projects.settings.rules.${hint}`)}</HoverHint>
    </div>
  );
}
