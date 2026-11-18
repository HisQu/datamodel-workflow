import type { TFunction } from "i18next";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import type { MergeRule, ProjectRules, RuleChangeValues, SystemRuleReason } from "../../../api/settingsApi";
import { groupNamer, newMemberGroupId, systemGroupName, type GroupNamer } from "../../../features/access";
import { ENFORCED_CHANGE_KIND, type ShownRule } from "../rules/shownRules";
import { ruleName } from "../settingsTexts";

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

/** The words for one project's rule values: its groups from its access list, the projects seen. */
export function ruleValueWords(t: TFunction, language: string | undefined, list: AccessList, projects: readonly { projectId: string; name: string }[]): Omit<RuleValueWords, "groupNamesThen"> {
  return {
    t,
    language,
    namer: groupNamer(t, list),
    ownGroups: list.groups.filter((group) => group.projectId === list.projectId),
    projectNames: new Map(projects.map((project) => [project.projectId, project.name])),
  };
}

/**
 * One rule's change, as History and Rules › Rule history both say it (the orchestrator, 18 Nov):
 * "rule: from → to", or "rule: value" where nothing was before or the value stayed; `null` where
 * the record carries no values (an older server) or the rule has none to name.
 */
export function ruleChangeText(rule: ShownRule, change: RuleChangeValues, words: Omit<RuleValueWords, "groupNamesThen">): string | null {
  const { t } = words;
  const named = { ...words, groupNamesThen: change.groupNamesThen };
  const to = change.after === null ? null : ruleValue(rule, change.after, named);
  if (to === null) return null;
  const from = change.before === null ? null : ruleValue(rule, change.before, named);
  const name = ruleName(t, rule);
  return from === null || from === to ? t("permissionHistory.ruleSet", { rule: name, to }) : t("permissionHistory.ruleChanged", { rule: name, from, to });
}

/** A rules record's reason as a screen says it: DMW's own in the reader's language, else the person's. */
export function ruleReasonText(t: TFunction, reason: string, systemReason: SystemRuleReason | null): string {
  return systemReason === null ? reason : t(`permissionHistory.systemReasons.${systemReason}`, { readers: systemGroupName(t, "readers") });
}

/**
 * A rule's value as the history names it (walk 4 of 17 Nov: "from → to"), one formatter per kind
 * of value: a group by its name then, on or off, projects by name, the enforced merge row's
 * words; `null` for an own-change rule without the enforced row.
 */
export function ruleValue(rule: ShownRule, rules: ProjectRules, words: RuleValueWords): string | null {
  const { t } = words;
  const onOff = (on: boolean) => t(on ? "permissionHistory.ruleOn" : "permissionHistory.ruleOff");
  switch (rule) {
    case "new_member_group":
      return groupValue(rules.newMemberGroup, words);
    case "publish_to_researchspace":
      return onOff(rules.publishToResearchSpace);
    case "installation_merges_system_changes":
      return onOff(rules.installationMergesSystemChanges);
    case "pinning_projects":
      return projectsValue(rules.pinningProjects, words);
    case "merge_rules":
      return mergeValue(rules.mergeRules[ENFORCED_CHANGE_KIND], t);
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
