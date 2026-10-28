import { useTranslation } from "react-i18next";
import type { Group } from "../../../api/groupsApi";
import { PROJECT_ROLE_CHOICES, type ProjectRole, type ProjectSummary } from "../../../api/projectsApi";
import { SELF_MERGE_VALUES, type ProjectRuleName, type ProjectRules, type RoleRuleField, type SelfMerge } from "../../../api/settingsApi";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { FORM_COMPACT_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import { ruleName } from "../settingsTexts";
import LibraryPinningField from "./LibraryPinningField";
import ServerKeyGroupsField from "./ServerKeyGroupsField";

/** The merge rule's columns: the author's project role. Readers author nothing. */
const AUTHOR_ROLES = [
  ["contributor", "contributor"],
  ["projectAdministrator", "project_administrator"],
] as const;

/**
 * The rules naming the roles allowed an action (F10's split, F17's form): releases, and who
 * may keep, edit any and approve project memories (ADR-0031 D5; built provisionally).
 */
const ROLE_RULES: readonly { readonly field: RoleRuleField; readonly name: ProjectRuleName; readonly hint: string }[] = [
  { field: "releaseRoles", name: "release_roles", hint: "releaseRolesHint" },
  { field: "memoryKeepRoles", name: "memory_keep_roles", hint: "memoryKeepRolesHint" },
  { field: "memoryEditRoles", name: "memory_edit_roles", hint: "memoryEditRolesHint" },
  { field: "memoryApproveRoles", name: "memory_approve_roles", hint: "memoryApproveRolesHint" },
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
      <Field label={ruleName(t, "new_member_role")} hint={t("projects.settings.rules.newMemberRoleHint")} layout="inline">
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

      <div className="space-y-1">
        <p className="app-label">{ruleName(t, "merge_rules")}</p>
        <p className={FORM_HELP_TEXT_CLASS}>{t("projects.settings.rules.mergeRulesHint")}</p>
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

      <div className="space-y-1">
        <OptionLabel>
          <input type="checkbox" checked={rules.personalSkillsInSharedThreads} disabled={onChange === undefined}
            onChange={(event) => { onChange?.({ ...rules, personalSkillsInSharedThreads: event.target.checked }); }} />
          {ruleName(t, "personal_skills_in_shared_threads")}
        </OptionLabel>
        <p className={FORM_HELP_TEXT_CLASS}>{t("projects.settings.rules.personalSkillsHint")}</p>
      </div>

      <div className="space-y-1">
        <OptionLabel>
          <input type="checkbox" checked={rules.publishToResearchSpace} disabled={onChange === undefined}
            onChange={(event) => { onChange?.({ ...rules, publishToResearchSpace: event.target.checked }); }} />
          {ruleName(t, "publish_to_researchspace")}
        </OptionLabel>
        <p className={FORM_HELP_TEXT_CLASS}>{t("projects.settings.rules.publishToResearchSpaceHint")}</p>
      </div>

      {ROLE_RULES.map(({ field, name, hint }) => (
        <FieldGroup key={field} legend={ruleName(t, name)} hint={t(`projects.settings.rules.${hint}`)} className="flex flex-wrap gap-x-4 gap-y-1">
          {PROJECT_ROLE_CHOICES.map((role) => (
            <OptionLabel key={role}>
              <input type="checkbox" checked={rules[field].includes(role)} disabled={onChange === undefined}
                onChange={(event) => { toggleRole(field, role, event.target.checked); }} />
              {roleName(role)}
            </OptionLabel>
          ))}
        </FieldGroup>
      ))}

      <div className="space-y-1">
        <OptionLabel>
          <input type="checkbox" checked={rules.installationMergesSystemChanges} disabled={onChange === undefined}
            onChange={(event) => { onChange?.({ ...rules, installationMergesSystemChanges: event.target.checked }); }} />
          {ruleName(t, "installation_merges_system_changes")}
        </OptionLabel>
        <p className={FORM_HELP_TEXT_CLASS}>{t("projects.settings.rules.installationMergesSystemChangesHint")}</p>
      </div>

      <ServerKeyGroupsField legend={ruleName(t, "server_key_groups")} hint={t("projects.settings.rules.serverKeyGroupsHint")}
        none={t("projects.settings.rules.serverKeyGroupsNone")} groupIds={rules.serverKeyGroups}
        groups={serverKeyGroups.groups} offered={serverKeyGroups.approved}
        onChange={onChange === undefined ? undefined : (named) => { onChange({ ...rules, serverKeyGroups: named }); }} />

      <LibraryPinningField pinningProjects={rules.pinningProjects} choices={pinningChoices}
        onChange={onChange === undefined ? undefined : (pinningProjects) => { onChange({ ...rules, pinningProjects }); }} />
    </div>
  );
}
