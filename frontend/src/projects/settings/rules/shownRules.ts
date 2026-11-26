import type { ProjectRuleName } from "../../../api/settingsApi";

/**
 * Which of a project's rules the screens show: those that act today. The others stay hidden,
 * their stored values untouched (personal skills in shared Runs waits to be built; the retired
 * rules are read nowhere). The Rules tab edits these, the history names their values (Sol,
 * 17 Nov: one selection for both).
 */

/** The rules the Rules tab edits, in its order: the one enforced own-change row (ADR-0028),
 * publishing to ResearchSpace (F5), the installation merging its own system changes (MA-C1)
 * and who may pin the project as a library (JD-2). */
export const RULES_TAB_RULES = [
  "merge_rules",
  "publish_to_researchspace",
  "installation_merges_system_changes",
  "pinning_projects",
] as const satisfies readonly ProjectRuleName[];

export type RulesTabRule = (typeof RULES_TAB_RULES)[number];

/** The rules people set: the Rules tab's, and the group new members join, set on the Access page. */
const SHOWN_RULES = [...RULES_TAB_RULES, "new_member_group"] as const satisfies readonly ProjectRuleName[];

export type ShownRule = (typeof SHOWN_RULES)[number];

export function isShownRule(rule: ProjectRuleName): rule is ShownRule {
  return (SHOWN_RULES as readonly ProjectRuleName[]).includes(rule);
}

/** The shown rules among `rules`, in the selection's order, so both views list a record's rules
 * alike (walk 6 of 17 Nov); empty where all are hidden, and then neither view shows the change. */
export function shownOf(rules: readonly ProjectRuleName[]): ShownRule[] {
  return SHOWN_RULES.filter((rule) => rules.includes(rule));
}

/**
 * The own-change row of tools and skills with code, of `merge_rules` (ADR-0028).
 */
export const ENFORCED_CHANGE_KIND = "executable";

/**
 * The row that decides whether members merge their own routine process work without a curator
 * (Johannes, 25 Nov, F-A; built provisionally, awaiting acceptance). The other rows wait for
 * ADR-0026 slice 2 and stay hidden (redesign R3-2 "Own changes").
 */
export const OWN_WORK_CHANGE_KIND = "process";
