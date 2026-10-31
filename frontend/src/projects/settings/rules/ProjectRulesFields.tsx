import { useTranslation } from "react-i18next";
import type { Group } from "../../../api/groupsApi";
import { PROJECT_ROLE_CHOICES, type ProjectRole, type ProjectSummary } from "../../../api/projectsApi";
import { SELF_MERGE_VALUES, type ProjectRuleName, type ProjectRules, type RoleRuleField, type SelfMerge } from "../../../api/settingsApi";
import HoverHint from "../../../ui/feedback/HoverHint";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { ruleName } from "../settingsTexts";
import LibraryPinningField from "./LibraryPinningField";
import GroupChoiceField from "../groups/GroupChoiceField";

/** The merge rule's columns: the author's project role. Readers author nothing. */
const AUTHOR_ROLES = [
  ["contributor", "contributor"],
  ["projectAdministrator", "project_administrator"],
] as const;

/** The rules naming the roles allowed an action (F10's split, F17's form): releases. */
const ROLE_RULES: readonly { readonly field: RoleRuleField; readonly name: ProjectRuleName; readonly hint: string }[] = [
  { field: "releaseRoles", name: "release_roles", hint: "releaseRolesHint" },
];

interface ProjectRulesFieldsProps {
  rules: ProjectRules;
  /** The projects a library may list as pinning it; omitted for the installation's defaults. */
  pinningChoices?: readonly ProjectSummary[];
  /** The groups the user can see and those approved for the server's keys (Q-SK-1); the rule offers only approved ones. */
  serverKeyGroups: { readonly groups: readonly Group[]; readonly approved: ReadonlySet<string> };
  /** Omitted: the rules are shown read-only. */
  onChange?: (rules: ProjectRules) => void;
}

/**
 * A project's rules (accounts.md ST-1): the role new members join with, who may merge their
 * own change per kind of change and role (ADR-0028), personal skills in shared Threads
 * (J-2), publishing releases to the installation's ResearchSpace (F5, module D applies it), which
 * roles may make releases (F17, built provisionally), which projects may pin it as a library
 * (JD-2), which groups run on the server's paid API keys (MA-C4) and whether the installation
 * merges its own system changes (MA-C1; both built provisionally). The project's settings and
 * the installation's defaults for new projects use it.
 */
export default function ProjectRulesFields({ rules, pinningChoices, serverKeyGroups, onChange }: ProjectRulesFieldsProps) {
  const { t } = useTranslation();
  const roleName = (role: ProjectRole) => t(`permissionHistory.roles.${role}`);
  const selfMergeName = (value: SelfMerge) => t(`projects.settings.selfMerge.${value}`);

  const toggleRole = (field: RoleRuleField, role: ProjectRole, allowed: boolean) => {
    const others = rules[field].filter((candidate) => candidate !== role);
    onChange?.({ ...rules, [field]: allowed ? [...others, role] : others });
  };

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
              <span id={control.id} className="font-semibold">{roleName(rules.newMemberRole)}</span>
            ) : (
              <select {...control} className={`${FORM_COMPACT_CONTROL_CLASS} max-w-xs`} value={rules.newMemberRole}
                onChange={(event) => { onChange({ ...rules, newMemberRole: event.target.value as ProjectRole }); }}>
                {PROJECT_ROLE_CHOICES.map((role) => <option key={role} value={role}>{roleName(role)}</option>)}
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

      {ROLE_RULES.map(({ field, name, hint }) => (
        <FieldGroup key={field} className="flex flex-wrap gap-x-4 gap-y-1"
          legend={<span className="inline-flex items-center gap-1">{ruleName(t, name)}<HoverHint name={ruleName(t, name)}>{t(`projects.settings.rules.${hint}`)}</HoverHint></span>}>
          {PROJECT_ROLE_CHOICES.map((role) => (
            <OptionLabel key={role}>
              <input type="checkbox" checked={rules[field].includes(role)} disabled={onChange === undefined}
                onChange={(event) => { toggleRole(field, role, event.target.checked); }} />
              {roleName(role)}
            </OptionLabel>
          ))}
        </FieldGroup>
      ))}

      <ToggleRule name="installation_merges_system_changes" hint="installationMergesSystemChangesHint" checked={rules.installationMergesSystemChanges}
        onChange={onChange && ((on) => { onChange({ ...rules, installationMergesSystemChanges: on }); })} />

      <GroupChoiceField legend={ruleName(t, "server_key_groups")} hint={t("projects.settings.rules.serverKeyGroupsHint")}
        none={t("projects.settings.rules.serverKeyGroupsNone")} groupIds={rules.serverKeyGroups}
        groups={serverKeyGroups.groups} offered={serverKeyGroups.approved}
        onChange={onChange === undefined ? undefined : (named) => { onChange({ ...rules, serverKeyGroups: named }); }} />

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
