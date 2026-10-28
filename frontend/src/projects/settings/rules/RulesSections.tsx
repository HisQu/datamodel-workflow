import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listGrantableGroups, listProjectGroups, type Group } from "../../../api/groupsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import { changeProjectRules, PROJECT_RULE_NAMES, type InstallationSettings, type ProjectSettings } from "../../../api/settingsApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import Chip from "../../../ui/feedback/Chip";
import ReasonedChangeForm from "../../../ui/forms/ReasonedChangeForm";
import Section from "../../../ui/forms/Section";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { useProjects } from "../../projectContext";
import { personName, ruleName } from "../settingsTexts";
import ProjectRulesFields from "./ProjectRulesFields";

/** Project rules that are decided but not available yet: listed, greyed out, with why. */
const PLANNED_RULES = ["writeBack"] as const;

interface RulesSectionsProps {
  projectId: string;
  settings: ProjectSettings;
  permitted: ReadonlySet<PermittedAction>;
  onChanged: () => void;
}

/**
 * The project's rules (accounts.md ST-1) and what the installation sets for every project
 * (ST-1), as GitHub and GitLab show them: each rule with who changed it last, when and
 * why; changing them needs a reason. Publishing to ResearchSpace (knowledge-data.md K-13)
 * is one of these rules; module D applies it. A library may list the projects that pin it
 * from those the user can see (JD-2), and name the groups that run on the server's paid API
 * keys among those account administrators approved (MA-C4, Q-SK-1).
 */
export default function RulesSections({ projectId, settings, permitted, onChanged }: RulesSectionsProps) {
  const { t, i18n } = useTranslation();
  const { projects } = useProjects();
  const pinningChoices = projects.status === "loaded" ? projects.value.filter((project) => project.projectId !== projectId) : [];
  const mayChange = permitted.has("manage_project_settings");
  const loadGroups = useCallback(
    (signal: AbortSignal): Promise<readonly Group[]> => (mayChange ? listGrantableGroups(projectId, signal) : listProjectGroups(projectId, signal)),
    [projectId, mayChange],
  );
  const { state: groups } = useLoad(loadGroups);
  // Only groups account administrators approved may be named (Q-SK-1).
  const approved = new Set(settings.installation.serverKeyGroups);
  const serverKeyGroupChoices = groups.status === "loaded" ? groups.value.filter((group) => approved.has(group.groupId)) : [];
  return (
    <>
      <Section title={t("projects.settings.rules.title")} hint={t("projects.settings.rules.hint")}>
        <ReasonedChangeForm
          value={settings.rules}
          mayChange={mayChange}
          onSave={async (rules, reason) => { await changeProjectRules(projectId, rules, reason); onChanged(); }}
        >
          {(rules, onChange) => <ProjectRulesFields rules={rules} pinningChoices={pinningChoices} serverKeyGroupChoices={serverKeyGroupChoices} onChange={onChange} />}
        </ReasonedChangeForm>
        <ul className="app-text-muted space-y-0.5 text-xs">
          {PROJECT_RULE_NAMES.map((name) => {
            const change = settings.lastChanges[name];
            return change === undefined ? null : (
              <li key={name}>
                {change.reason === ""
                  ? t("projects.settings.rules.fromDefaults", { rule: ruleName(t, name), at: formatDateTime(change.at, i18n.language) })
                  : t("projects.settings.rules.lastChange", { rule: ruleName(t, name), name: personName(t, change.actor), at: formatDateTime(change.at, i18n.language), reason: change.reason })}
              </li>
            );
          })}
        </ul>
        <ul className="app-divide-y">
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
      <InstallationLimits installation={settings.installation} />
    </>
  );
}

function InstallationLimits({ installation }: { installation: InstallationSettings }) {
  const { t } = useTranslation();
  const yesNo = (value: boolean) => t(value ? "projects.settings.defaults.yes" : "projects.settings.defaults.no");
  return (
    <Section title={t("projects.settings.defaults.title")} hint={t("projects.settings.defaults.hint")}>
      <dl className="text-sm">
        <DefinitionListItem term={t("administration.installation.membersCreateProjects")}>{yesNo(installation.membersCreateProjects)}</DefinitionListItem>
        <DefinitionListItem term={t("administration.installation.memberProjectLimit")}>
          {installation.memberProjectLimit === null ? t("projects.settings.defaults.noLimit") : String(installation.memberProjectLimit)}
        </DefinitionListItem>
        <DefinitionListItem term={t("administration.installation.creatorCurates")}>{yesNo(installation.creatorCurates)}</DefinitionListItem>
      </dl>
    </Section>
  );
}
