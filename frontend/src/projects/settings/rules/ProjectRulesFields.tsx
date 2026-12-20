import { useTranslation } from "react-i18next";
import type { ProjectSummary } from "../../../api/projectsApi";
import type { ProjectRules } from "../../../api/settingsApi";
import HoverHint from "../../../ui/feedback/HoverHint";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { mergeRowName, ruleName } from "../settingsTexts";
import LibraryPinningField from "./LibraryPinningField";
import SecondCuratorRule from "./SecondCuratorRule";
import { MERGE_RULE_ROWS, RULES_TAB_RULES, type RulesTabRule } from "./shownRules";

interface ProjectRulesFieldsProps {
  rules: ProjectRules;
  /** The rules new projects start with, whose merge rows are marked as the default; omitted where none is marked. */
  defaults?: ProjectRules;
  /** The projects a library may list as pinning it; omitted for the installation's defaults. */
  pinningChoices?: readonly ProjectSummary[];
  /** The number the large-batch rule takes when switched on, as the server says it; omitted, as for the installation's
   * defaults (PRV-160), the rule is not shown and keeps its value. */
  largeBatchPilotAboveWhenOn?: number;
  /** Omitted: the rules are shown read-only. */
  onChange?: (rules: ProjectRules) => void;
}

/**
 * A project's rules as far as they act today (accounts.md ST-1, redesign R3-2 "Project rules"):
 * per kind of change, whether an author's own change needs another curator (ADR-0028, F-A for
 * routine process work), publishing releases to
 * the installation's ResearchSpace (F5), which projects may pin it as a library (JD-2),
 * whether the installation merges its own system changes (MA-C1, PRV-048) and
 * whether large batches need a pilot (R10, off by default), in the order of `RULES_TAB_RULES`. Rules that don't act yet stay hidden, their stored values untouched.
 * The project's settings and the installation's defaults for new projects use it.
 */
export default function ProjectRulesFields(props: ProjectRulesFieldsProps) {
  return (
    <div className="space-y-4 text-sm">
      {RULES_TAB_RULES.map((rule) => (
        <RuleField key={rule} rule={rule} {...props} />
      ))}
    </div>
  );
}

function RuleField({
  rule,
  rules,
  defaults,
  pinningChoices,
  largeBatchPilotAboveWhenOn,
  onChange,
}: ProjectRulesFieldsProps & { rule: RulesTabRule }) {
  switch (rule) {
    case "merge_rules":
      return <MergeRuleFields rules={rules} defaults={defaults} onChange={onChange} />;
    case "publish_to_researchspace":
      return (
        <ToggleRule
          name={rule}
          hint="publishToResearchSpaceHint"
          checked={rules.publishToResearchSpace}
          onChange={
            onChange &&
            ((on) => {
              onChange({ ...rules, publishToResearchSpace: on });
            })
          }
        />
      );
    case "installation_merges_system_changes":
      return (
        <ToggleRule
          name={rule}
          hint="installationMergesSystemChangesHint"
          checked={rules.installationMergesSystemChanges}
          onChange={
            onChange &&
            ((on) => {
              onChange({ ...rules, installationMergesSystemChanges: on });
            })
          }
        />
      );
    case "pinning_projects":
      return (
        <LibraryPinningField
          pinningProjects={rules.pinningProjects}
          choices={pinningChoices}
          onChange={
            onChange === undefined
              ? undefined
              : (pinningProjects) => {
                  onChange({ ...rules, pinningProjects });
                }
          }
        />
      );
    case "large_batch_pilot_above":
      return largeBatchPilotAboveWhenOn === undefined ? null : (
        <ToggleRule
          name={rule}
          hint="largeBatchPilotAboveHint"
          count={rules.largeBatchPilotAbove ?? largeBatchPilotAboveWhenOn}
          checked={rules.largeBatchPilotAbove !== null}
          onChange={
            onChange &&
            ((on) => {
              onChange({ ...rules, largeBatchPilotAbove: on ? largeBatchPilotAboveWhenOn : null });
            })
          }
        />
      );
  }
}

/** One own-change row per kind of change a merge reads, each with what it covers on hover, after one sentence on what
 * asks for a second person. */
function MergeRuleFields({
  rules,
  defaults,
  onChange,
}: Pick<ProjectRulesFieldsProps, "rules" | "defaults" | "onChange">) {
  const { t } = useTranslation();
  return (
    <>
      <p>{t("projects.settings.rules.mergeRowsIntro")}</p>
      {MERGE_RULE_ROWS.map((kind) => {
        const rule = rules.mergeRules[kind];
        return rule === undefined ? null : (
          <SecondCuratorRule
            key={kind}
            label={mergeRowName(t, kind)}
            explanation={t(`projects.settings.rules.mergeRowHints.${kind}`)}
            rule={rule}
            defaultRule={defaults?.mergeRules[kind]}
            onChange={
              onChange &&
              ((merge) => {
                onChange({ ...rules, mergeRules: { ...rules.mergeRules, [kind]: merge } });
              })
            }
          />
        );
      })}
    </>
  );
}

interface ToggleRuleProps {
  name: RulesTabRule;
  /** The key under `projects.settings.rules` of what the rule does. */
  hint: string;
  checked: boolean;
  /** The number the hint names, where it names one. */
  count?: number;
  /** Omitted: shown read-only. */
  onChange: ((on: boolean) => void) | undefined;
}

/** A rule that is on or off, with what it does on hover or focus. */
function ToggleRule({ name, hint, checked, count, onChange }: ToggleRuleProps) {
  const { t } = useTranslation();
  return (
    <div className="flex items-center gap-1">
      <OptionLabel>
        <input
          type="checkbox"
          checked={checked}
          disabled={onChange === undefined}
          onChange={(event) => {
            onChange?.(event.target.checked);
          }}
        />
        {ruleName(t, name)}
      </OptionLabel>
      <HoverHint name={ruleName(t, name)}>{t(`projects.settings.rules.${hint}`, { count })}</HoverHint>
    </div>
  );
}
