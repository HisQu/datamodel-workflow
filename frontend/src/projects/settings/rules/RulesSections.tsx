import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import type { PermittedAction } from "../../../api/permittedActions";
import { readProjectRules, type InstallationSwitches, type ProjectRule } from "../../../api/projectRulesApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { personName, ruleText } from "../settingsTexts";
import RuleChangeDialog from "./RuleChangeDialog";

/** Rules that are decided but not available yet: listed, greyed out, with why (WA-5). */
const PLANNED_RULES = ["writeBack"] as const;

interface RulesSectionsProps {
  projectId: string;
  permitted: ReadonlySet<PermittedAction>;
}

/**
 * The project's rules and the installation's defaults (accounts.md PS-1, PS-4), as GitHub
 * and GitLab show repository rules: each with its value, whether it differs from the
 * default, and who changed it last, when and why.
 */
export default function RulesSections({ projectId, permitted }: RulesSectionsProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readProjectRules(projectId, signal), [projectId]);
  const { state, reload, refresh } = useLoad(load);

  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  return (
    <>
      <Section title={t("projects.settings.rules.title")} hint={t("projects.settings.rules.hint")}>
        <ul className="app-divide-y">
          {state.value.rules.map((rule) => (
            <RuleRow key={rule.name} projectId={projectId} rule={rule} mayChange={permitted.has("manage_project_settings")} onChanged={refresh} />
          ))}
          {PLANNED_RULES.map((planned) => (
            <li key={planned} className="py-3 opacity-60" aria-disabled="true">
              <div className="flex flex-wrap items-center gap-2">
                <p className="font-semibold">{t(`projects.settings.planned.${planned}.title`)}</p>
                <Chip>{t("projects.settings.planned.notYet")}</Chip>
              </div>
              <p className="app-text-muted text-sm">{t(`projects.settings.planned.${planned}.reason`)}</p>
            </li>
          ))}
        </ul>
      </Section>
      <DefaultsSection rules={state.value.rules} installation={state.value.installation} />
    </>
  );
}

function RuleRow({ projectId, rule, mayChange, onChanged }: { projectId: string; rule: ProjectRule; mayChange: boolean; onChanged: () => void }) {
  const { t, i18n } = useTranslation();
  const [changing, setChanging] = useState(false);
  const change = rule.lastChange;
  return (
    <li className="space-y-1 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <p className="font-semibold">{ruleText(t, rule.name, "title")}</p>
        <Chip tone="info">{ruleText(t, rule.name, `values.${rule.value}`)}</Chip>
        {rule.value === rule.installationDefault ? null : <Chip tone="warning">{t("projects.settings.rules.differsFromDefault")}</Chip>}
        {mayChange ? (
          <AppButton className="ml-auto" variant="secondary" size="sm" onClick={() => { setChanging(true); }}>{t("projects.settings.rules.change")}</AppButton>
        ) : null}
      </div>
      <p className="app-text-muted text-sm">{ruleText(t, rule.name, "description")}</p>
      <p className="app-text-muted text-xs">
        {change === null
          ? t("projects.settings.rules.neverChanged")
          : t("projects.settings.rules.lastChange", { name: personName(t, change.actor), at: formatDateTime(change.at, i18n.language), reason: change.reason })}
      </p>
      {changing ? <RuleChangeDialog projectId={projectId} rule={rule} onChanged={onChanged} onClose={() => { setChanging(false); }} /> : null}
    </li>
  );
}

function DefaultsSection({ rules, installation }: { rules: readonly ProjectRule[]; installation: InstallationSwitches }) {
  const { t } = useTranslation();
  const yesNo = (value: boolean) => t(value ? "projects.settings.defaults.yes" : "projects.settings.defaults.no");
  const rows: readonly (readonly [string, string])[] = [
    ...rules.map((rule) => [ruleText(t, rule.name, "title"), ruleText(t, rule.name, `values.${rule.installationDefault}`)] as const),
    [t("projects.settings.defaults.membersCreateProjects"), yesNo(installation.membersCreateProjects)],
    [
      t("projects.settings.defaults.memberProjectLimit"),
      installation.memberProjectLimit === null ? t("projects.settings.defaults.noLimit") : String(installation.memberProjectLimit),
    ],
    [t("projects.settings.defaults.creatorCurates"), yesNo(installation.creatorCurates)],
  ];
  return (
    <Section title={t("projects.settings.defaults.title")} hint={t("projects.settings.defaults.hint")}>
      <dl className="text-sm">
        {rows.map(([name, value]) => (
          <DefinitionListItem key={name} term={name}>{value}</DefinitionListItem>
        ))}
      </dl>
    </Section>
  );
}
