import type { TFunction } from "i18next";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import type { MergeRule, ProjectRules, RuleChangeValues } from "../../../api/settingsApi";
import { groupNamer, newMemberGroupId, systemGroupName, type GroupNamer } from "../../../features/access";
import { MERGE_RULE_ROWS, type ShownRule } from "../rules/shownRules";
import { mergeRowName, ruleName } from "../settingsTexts";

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
export function ruleValueWords(
  t: TFunction,
  language: string | undefined,
  list: AccessList,
  projects: readonly { projectId: string; name: string }[],
): Omit<RuleValueWords, "groupNamesThen"> {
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
export function ruleChangeText(
  rule: ShownRule,
  change: RuleChangeValues,
  words: Omit<RuleValueWords, "groupNamesThen">,
): string | null {
  const { t } = words;
  if (change.after === null) return null;
  if (rule === "merge_rules") return mergeChangeText(change.before, change.after, t);
  const named = { ...words, groupNamesThen: change.groupNamesThen };
  const to = ruleValue(rule, change.after, named);
  const from = change.before === null ? null : ruleValue(rule, change.before, named);
  return changeText(ruleName(t, rule), from, to, t);
}

function changeText(rule: string, from: string | null, to: string, t: TFunction): string {
  return from === null || from === to
    ? t("permissionHistory.ruleSet", { rule, to })
    : t("permissionHistory.ruleChanged", { rule, from, to });
}

/**
 * A rule's value as the history names it (walk 4 of 17 Nov: "from → to"), one formatter per kind
 * of value: a group by its name then, on or off, projects by name.
 */
function ruleValue(rule: Exclude<ShownRule, "merge_rules">, rules: ProjectRules, words: RuleValueWords): string {
  const { t } = words;
  const onOff = (on: boolean) => t(on ? "permissionHistory.ruleOn" : "permissionHistory.ruleOff");
  switch (rule) {
    case "new_member_group":
      return groupValue(rules.newMemberGroup, words);
    case "publish_to_researchspace":
      return onOff(rules.publishToResearchSpace);
    case "installation_merges_system_changes":
      return onOff(rules.installationMergesSystemChanges);
    case "large_batch_pilot_above":
      return rules.largeBatchPilotAbove === null
        ? onOff(false)
        : t("permissionHistory.ruleAbove", { count: rules.largeBatchPilotAbove });
    case "pinning_projects":
      return projectsValue(rules.pinningProjects, words);
  }
}

/** The shown own-change rows a record set or changed, each "row: from → to" (or "row: value" where
 * nothing was before); `null` where no shown row changed. */
function mergeChangeText(before: ProjectRules | null, after: ProjectRules, t: TFunction): string | null {
  const rows = MERGE_RULE_ROWS.flatMap((kind) => {
    const to = mergeValue(after.mergeRules[kind], t);
    const from = before === null ? null : mergeValue(before.mergeRules[kind], t);
    return to === null || (before !== null && from === to) ? [] : [changeText(mergeRowName(t, kind), from, to, t)];
  });
  return rows.length === 0 ? null : rows.join("; ");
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
