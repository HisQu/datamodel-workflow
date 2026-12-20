import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readAccessList } from "../../../api/access/accessApi";
import { PROJECT_RULE_NAMES, type ProjectSettings } from "../../../api/settingsApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { useProjects } from "../../projectContext";
import { ruleChangeText, ruleValueWords } from "../history/ruleValues";
import { personName, ruleName } from "../settingsTexts";
import { shownOf, type ShownRule } from "./shownRules";

/**
 * Who changed each rule last, when and why (accounts.md ST-1), on demand (P-C): the rules still
 * as the installation set them when the project was created share one line. This differs on
 * purpose from History's first entry, which lists every rule the creation set (Sol, 17 Nov).
 * Only the rules the screens show, by the names the Rules tab gives them, in the selection's order.
 * Each change says "from → to" as History does (the orchestrator, 18 Nov): History needs Manage
 * people, and whoever changes rules sees their change here; the values name the project's groups,
 * so its access list is read, as anyone who reads the project may.
 */
export default function RuleHistory({
  projectId,
  lastChanges,
}: {
  projectId: string;
  lastChanges: ProjectSettings["lastChanges"];
}) {
  const { t, i18n } = useTranslation();
  const { projects } = useProjects();
  const { state } = useLoad(useCallback((signal: AbortSignal) => readAccessList(projectId, signal), [projectId]));
  const words =
    state.status === "loaded"
      ? ruleValueWords(t, i18n.resolvedLanguage, state.value, projects.status === "loaded" ? projects.value : [])
      : null;
  const at = (when: string) => formatDateTime(when, i18n.language);
  const changes = shownOf(PROJECT_RULE_NAMES).flatMap((name) => {
    const change = lastChanges[name];
    return change === undefined ? [] : [{ name, change }];
  });
  const fromDefaults = new Map<string, ShownRule[]>();
  for (const { name, change } of changes) {
    if (change.reason === "" && !change.groupRemoved)
      fromDefaults.set(change.at, [...(fromDefaults.get(change.at) ?? []), name]);
  }
  if (changes.length === 0) return null;
  return (
    <details className="app-text-muted text-xs">
      <summary className="cursor-pointer">{t("projects.settings.rules.history")}</summary>
      <ul className="mt-1 space-y-0.5">
        {changes
          .filter(({ change }) => change.reason !== "" || change.groupRemoved)
          .map(({ name, change }) => {
            const text = (words === null ? null : ruleChangeText(name, change, words)) ?? ruleName(t, name);
            const who = { change: text, name: personName(t, change.actor), at: at(change.at) };
            // Walk 8 of 19 Nov: once the group the rule names is deleted, its removal is the change.
            return (
              <li key={name}>
                {change.groupRemoved
                  ? t("projects.settings.rules.lastRemoval", {
                      ...who,
                      group: change.groupNamesThen.get(change.before?.newMemberGroup ?? "") ?? "",
                    })
                  : t("projects.settings.rules.lastChange", { ...who, reason: change.reason })}
              </li>
            );
          })}
        {[...fromDefaults].map(([when, names]) => (
          <li key={when}>
            {t("projects.settings.rules.fromDefaults", {
              rules: names.map((name) => ruleName(t, name)).join(", "),
              at: at(when),
            })}
          </li>
        ))}
      </ul>
    </details>
  );
}
