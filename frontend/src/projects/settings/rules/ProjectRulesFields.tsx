import { useTranslation } from "react-i18next";
import type { ProjectSummary } from "../../../api/projectsApi";
import type { ProjectRuleName, ProjectRules } from "../../../api/settingsApi";
import HoverHint from "../../../ui/feedback/HoverHint";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { ruleName } from "../settingsTexts";
import LibraryPinningField from "./LibraryPinningField";
import SecondCuratorRule from "./SecondCuratorRule";
import { ENFORCED_CHANGE_KIND, RULES_TAB_RULES, type RulesTabRule } from "./shownRules";


interface ProjectRulesFieldsProps {
  rules: ProjectRules;
  /** The projects a library may list as pinning it; omitted for the installation's defaults. */
  pinningChoices?: readonly ProjectSummary[];
  /** Omitted: the rules are shown read-only. */
  onChange?: (rules: ProjectRules) => void;
}

/**
 * A project's rules as far as they act today (accounts.md ST-1, redesign R3-2 "Project rules"):
 * whether tools and skills with code need a second curator (ADR-0028), publishing releases to
 * the installation's ResearchSpace (F5), which projects may pin it as a library (JD-2) and
 * whether the installation merges its own system changes (MA-C1, built provisionally), in the
 * order of `RULES_TAB_RULES`. Rules that don't act yet stay hidden, their stored values untouched.
 * The project's settings and the installation's defaults for new projects use it.
 */
export default function ProjectRulesFields(props: ProjectRulesFieldsProps) {
  return <div className="space-y-4 text-sm">{RULES_TAB_RULES.map((rule) => <RuleField key={rule} rule={rule} {...props} />)}</div>;
}

function RuleField({ rule, rules, pinningChoices, onChange }: ProjectRulesFieldsProps & { rule: RulesTabRule }) {
  switch (rule) {
    case "merge_rules": {
      const enforced = rules.mergeRules[ENFORCED_CHANGE_KIND];
      return enforced === undefined ? null : (
        <SecondCuratorRule rule={enforced} onChange={onChange && ((merge) => { onChange({ ...rules, mergeRules: { ...rules.mergeRules, [ENFORCED_CHANGE_KIND]: merge } }); })} />
      );
    }
    case "publish_to_researchspace":
      return (
        <ToggleRule name={rule} hint="publishToResearchSpaceHint" checked={rules.publishToResearchSpace}
          onChange={onChange && ((on) => { onChange({ ...rules, publishToResearchSpace: on }); })} />
      );
    case "installation_merges_system_changes":
      return (
        <ToggleRule name={rule} hint="installationMergesSystemChangesHint" checked={rules.installationMergesSystemChanges}
          onChange={onChange && ((on) => { onChange({ ...rules, installationMergesSystemChanges: on }); })} />
      );
    case "pinning_projects":
      return (
        <LibraryPinningField pinningProjects={rules.pinningProjects} choices={pinningChoices}
          onChange={onChange === undefined ? undefined : (pinningProjects) => { onChange({ ...rules, pinningProjects }); }} />
      );
  }
}

interface ToggleRuleProps {
  name: ProjectRuleName;
  /** The key under `projects.settings.rules` of what the rule does. */
  hint: string;
  checked: boolean;
  /** Omitted: shown read-only. */
  onChange: ((on: boolean) => void) | undefined;
}

/** A rule that is on or off, with what it does on hover or focus. */
function ToggleRule({ name, hint, checked, onChange }: ToggleRuleProps) {
  const { t } = useTranslation();
  return (
    <div className="flex items-center gap-1">
      <OptionLabel>
        <input type="checkbox" checked={checked} disabled={onChange === undefined} onChange={(event) => { onChange?.(event.target.checked); }} />
        {ruleName(t, name)}
      </OptionLabel>
      <HoverHint name={ruleName(t, name)}>{t(`projects.settings.rules.${hint}`)}</HoverHint>
    </div>
  );
}
