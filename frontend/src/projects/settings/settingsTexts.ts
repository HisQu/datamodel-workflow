import type { TFunction } from "i18next";
import type { HistoryPerson } from "../../api/people";
import type { ChangeKind } from "../../api/settingsApi";
import type { ShownRule } from "./rules/shownRules";

/** The name of a project rule, as the settings page and the history show it. */
export function ruleName(t: TFunction, rule: ShownRule): string {
  return t(`projects.settings.rules.names.${rule}`);
}

/** One own-change row of `merge_rules`, as the Rules tab and the history name it. */
export function mergeRowName(t: TFunction, kind: ChangeKind): string {
  return t(`projects.settings.rules.mergeRows.${kind}`);
}

/** A person's display name; a removed account is named as such. */
export function personName(t: TFunction, person: HistoryPerson | null): string {
  return person?.displayName ?? t("permissionHistory.removedAccount");
}
