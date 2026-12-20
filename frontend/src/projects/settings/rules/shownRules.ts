import { CHANGE_KINDS, type ChangeKind, type ProjectRuleName } from "../../../api/settingsApi";

/**
 * Which of a project's rules the screens show: those that act today. The others stay hidden,
 * their stored values untouched (personal skills in shared Runs waits to be built; the retired
 * rules are read nowhere). The Rules tab edits these, the history names their values (Sol,
 * 17 Nov: one selection for both).
 */

/** The rules the Rules tab edits, in its order: who may merge their own change (ADR-0028),
 * publishing to ResearchSpace (F5), the installation merging its own system changes (MA-C1),
 * who may pin the project as a library (JD-2) and whether large batches need a pilot (R10). */
export const RULES_TAB_RULES = [
  "merge_rules",
  "publish_to_researchspace",
  "installation_merges_system_changes",
  "pinning_projects",
  "large_batch_pilot_above",
] as const satisfies readonly ProjectRuleName[];

export type RulesTabRule = (typeof RULES_TAB_RULES)[number];

/** The rules people set: the Rules tab's, and the group new members join, set on the Access page. */
const SHOWN_RULES = [...RULES_TAB_RULES, "new_member_group"] as const satisfies readonly ProjectRuleName[];

export type ShownRule = (typeof SHOWN_RULES)[number];

/** The shown rules among `rules`, in the selection's order, so both views list a record's rules
 * alike (walk 6 of 17 Nov); empty where all are hidden, and then neither view shows the change. */
export function shownOf(rules: readonly ProjectRuleName[]): ShownRule[] {
  return SHOWN_RULES.filter((rule) => rules.includes(rule));
}

/** Rows of `merge_rules` no merge reads, hidden with their stored values untouched: `editorial`
 * never restricts a curator (the server's `ROUTINE_CHANGE_KINDS`), and `change_class` never yields
 * `corpus` or `knowledge_data`. */
const UNREAD_CHANGE_KINDS: ReadonlySet<ChangeKind> = new Set(["editorial", "corpus", "knowledge_data"]);

/** The own-change rows of `merge_rules` the screens show, in the server's order (ADR-0028-D2, D3). */
export const MERGE_RULE_ROWS: readonly ChangeKind[] = CHANGE_KINDS.filter((kind) => !UNREAD_CHANGE_KINDS.has(kind));
