import type { TFunction } from "i18next";
import type { ListedGroup } from "../../../api/access/accessModel";
import type { MergeRule, ProjectRuleName, ProjectRules } from "../../../api/settingsApi";
import { newMemberGroupId, systemGroupName, type GroupNamer } from "../../../features/access";

/** What naming a rule's value needs: the words, the project's groups and the projects' names. */
export interface RuleValueWords {
  readonly t: TFunction;
  readonly language: string | undefined;
  readonly namer: GroupNamer;
  /** The project's own groups, in its list. */
  readonly ownGroups: readonly ListedGroup[];
  /** The groups the record names, by their names at its time, where the history kept one. */
  readonly groupNamesThen: ReadonlyMap<string, string>;
  /** The projects the user can see, by ID. */
  readonly projectNames: ReadonlyMap<string, string>;
}

/** The one own-change row DMW enforces (ADR-0028), the one the history names. */
const ENFORCED_CHANGE_KIND = "executable";

/**
 * A rule's value as the history names it (walk 4 of 17 Nov: "from → to"), one formatter per kind
 * of value: a group by its name then, on or off, projects by name, the enforced merge row's
 * words. `null` for a retired rule, which has no value to show.
 */
export function ruleValue(rule: ProjectRuleName, rules: ProjectRules, words: RuleValueWords): string | null {
  const { t } = words;
  const onOff = (on: boolean) => t(on ? "permissionHistory.ruleOn" : "permissionHistory.ruleOff");
  switch (rule) {
    case "new_member_group":
      return groupValue(rules.newMemberGroup, words);
    case "personal_skills_in_shared_threads":
      return onOff(rules.personalSkillsInSharedThreads);
    case "publish_to_researchspace":
      return onOff(rules.publishToResearchSpace);
    case "installation_merges_system_changes":
      return onOff(rules.installationMergesSystemChanges);
    case "pinning_projects":
      return projectsValue(rules.pinningProjects, words);
    case "merge_rules":
      return mergeValue(rules.mergeRules[ENFORCED_CHANGE_KIND], t);
    case "new_member_role":
    case "release_roles":
    case "server_key_groups":
      return null;
  }
}

/** The group new members join: unset, the project's Readers; a group the history kept a name for
 * by that name (DMW's own in the user's language); else by today's name, and said so. */
function groupValue(groupId: string | null, { t, namer, ownGroups, groupNamesThen }: RuleValueWords): string {
  const id = groupId ?? newMemberGroupId(ownGroups, null);
  if (id === undefined) return t("access.removedGroup");
  const then = groupNamesThen.get(id);
  if (then !== undefined) return namer.recorded(id, then);
  const own = ownGroups.find((group) => group.groupId === id);
  if (own === undefined || own.system !== null || groupId === null) return namer.name(id);
  return t("permissionHistory.groupNameNow", { group: namer.name(id) });
}

function projectsValue(projectIds: readonly string[] | null, { t, language, projectNames }: RuleValueWords): string {
  if (projectIds === null) return t("permissionHistory.everyProject");
  if (projectIds.length === 0) return t("permissionHistory.noProject");
  const names = projectIds.map((id) => projectNames.get(id) ?? t("projects.settings.rules.pinningProjectOther"));
  return new Intl.ListFormat(language, { type: "conjunction" }).format(names);
}

function mergeValue(rule: MergeRule | undefined, t: TFunction): string | null {
  if (rule === undefined) return null;
  const word = (value: MergeRule["contributor"]) => t(`projects.settings.secondCurator.${value}`);
  if (rule.contributor === rule.projectAdministrator) return word(rule.contributor);
  return t("permissionHistory.mergeRows", {
    administrators: systemGroupName(t, "project_administrators"),
    administratorsValue: word(rule.projectAdministrator),
    others: t("projects.settings.rules.otherAuthors"),
    othersValue: word(rule.contributor),
  });
}
