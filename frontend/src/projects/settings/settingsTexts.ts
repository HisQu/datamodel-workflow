import type { TFunction } from "i18next";
import type { HistoryPerson } from "../../api/permissionHistoryApi";
import type { ProjectRuleName } from "../../api/projectRulesApi";

/** One text of a project rule: its title, description or the name of one of its values. */
export function ruleText(t: TFunction, rule: ProjectRuleName, key: string): string {
  return t(`projects.settings.rules.${rule}.${key}`);
}

/** A person's display name; a removed account is named as such. */
export function personName(t: TFunction, person: HistoryPerson | null): string {
  return person?.displayName ?? t("permissionHistory.removedAccount");
}
