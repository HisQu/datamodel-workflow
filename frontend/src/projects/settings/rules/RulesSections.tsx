import { useTranslation } from "react-i18next";
import type { PermittedAction } from "../../../api/permittedActions";
import { changeProjectRules, type InstallationSettings, type ProjectSettings } from "../../../api/settingsApi";
import Chip from "../../../ui/feedback/Chip";
import ReasonedChangeForm from "../../../ui/forms/ReasonedChangeForm";
import Section from "../../../ui/forms/Section";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { useProjects } from "../../projectContext";
import ProjectRulesFields from "./ProjectRulesFields";
import RuleHistory from "./RuleHistory";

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
 * from those the user can see (JD-2).
 */
export default function RulesSections({ projectId, settings, permitted, onChanged }: RulesSectionsProps) {
  const { t } = useTranslation();
  const { projects } = useProjects();
  const pinningChoices = projects.status === "loaded" ? projects.value.filter((project) => project.projectId !== projectId) : [];
  const mayChange = permitted.has("manage_project_settings");
  return (
    <div className="max-w-4xl space-y-8">
      <Section title={t("projects.settings.rules.title")}>
        <ReasonedChangeForm
          value={settings.rules}
          mayChange={mayChange}
          onSave={async (rules, reason) => { await changeProjectRules(projectId, rules, reason); onChanged(); }}
        >
          {(rules, onChange) => <ProjectRulesFields rules={rules} pinningChoices={pinningChoices} onChange={onChange} />}
        </ReasonedChangeForm>
        <RuleHistory lastChanges={settings.lastChanges} />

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
    </div>
  );
}

function InstallationLimits({ installation }: { installation: InstallationSettings }) {
  const { t } = useTranslation();
  const yesNo = (value: boolean) => t(value ? "projects.settings.defaults.yes" : "projects.settings.defaults.no");
  return (
    <Section title={t("projects.settings.defaults.title")} hint={t("projects.settings.defaults.hint")}>
      <dl className="text-sm">
        <DefinitionListItem term={t("administration.installation.memberProjectLimit")}>
          {installation.memberProjectLimit === null ? t("projects.settings.defaults.noLimit") : String(installation.memberProjectLimit)}
        </DefinitionListItem>
        <DefinitionListItem term={t("administration.installation.creatorCurates")}>{yesNo(installation.creatorCurates)}</DefinitionListItem>
      </dl>
    </Section>
  );
}
