import { useTranslation } from "react-i18next";
import { PROJECT_RULE_NAMES, type ProjectSettings } from "../../../api/settingsApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { personName, ruleName } from "../settingsTexts";
import { shownOf } from "./shownRules";

/**
 * Who changed each rule last, when and why (accounts.md ST-1), on demand (P-C), and one line for
 * the rules the installation's defaults set when the project was created: every shown rule, as
 * History's entry of that record lists them (walk 6 of 17 Nov), a rule changed since included.
 * Only the rules the screens show, by the names the Rules tab gives them, in the selection's order.
 */
export default function RuleHistory({ lastChanges }: { lastChanges: ProjectSettings["lastChanges"] }) {
  const { t, i18n } = useTranslation();
  const at = (when: string) => formatDateTime(when, i18n.language);
  const changes = shownOf(PROJECT_RULE_NAMES).flatMap((name) => {
    const change = lastChanges[name];
    return change === undefined ? [] : [{ name, change }];
  });
  // The project's first record names every rule; a rule still as it set it dates it.
  const created = changes.map(({ change }) => change).filter((change) => change.reason === "").map((change) => change.at).sort()[0];
  if (changes.length === 0) return null;
  return (
    <details className="app-text-muted text-xs">
      <summary className="cursor-pointer">{t("projects.settings.rules.history")}</summary>
      <ul className="mt-1 space-y-0.5">
        {changes.filter(({ change }) => change.reason !== "").map(({ name, change }) => (
          <li key={name}>{t("projects.settings.rules.lastChange", { rule: ruleName(t, name), name: personName(t, change.actor), at: at(change.at), reason: change.reason })}</li>
        ))}
        {created === undefined ? null : (
          <li>{t("projects.settings.rules.fromDefaults", { rules: changes.map(({ name }) => ruleName(t, name)).join(", "), at: at(created) })}</li>
        )}
      </ul>
    </details>
  );
}
