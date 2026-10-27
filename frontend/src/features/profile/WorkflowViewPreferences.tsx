import { useTranslation } from "react-i18next";
import { WORKFLOW_GRAPH_DENSITIES, WORKFLOW_GRAPH_LAYOUTS, type UserPreferencesChange } from "../../api/userPreferencesApi";
import ErrorNotice from "../../errors/ErrorNotice";
import FieldGroup from "../../ui/forms/FieldGroup";
import OptionLabel from "../../ui/forms/OptionLabel";
import { changePreferences, useUserPreferences } from "./preferences/userPreferences";

/**
 * The Workflow graph's density (D14) and layout (F59), kept with the account: the same on
 * every device.
 */
export default function WorkflowViewPreferences() {
  const { t } = useTranslation();
  const { preferences, saving, status, error } = useUserPreferences();
  const disabled = saving || status === "loading";
  return (
    <section className="mt-6 space-y-3">
      <h2 className="app-title text-base font-semibold">{t("profile.workflowView.title")}</h2>
      <Choices
        legend={t("profile.workflowView.density")}
        name="workflowGraphDensity"
        disabled={disabled}
        options={WORKFLOW_GRAPH_DENSITIES.map((density) => ({
          value: density,
          label: t(`workflows.density.options.${density}`),
          help: t(`workflows.density.help.${density}`),
          change: { workflowGraphDensity: density },
        }))}
        chosen={preferences.workflowGraphDensity}
      />
      <Choices
        legend={t("profile.workflowView.layout")}
        name="workflowGraphLayout"
        disabled={disabled}
        options={WORKFLOW_GRAPH_LAYOUTS.map((layout) => ({
          value: layout,
          label: t(`workflows.layout.options.${layout}`),
          help: t(`workflows.layout.help.${layout}`),
          change: { workflowGraphLayout: layout },
        }))}
        chosen={preferences.workflowGraphLayout}
      />
      <p className="app-help-text text-xs">{t("profile.workflowView.saved")}</p>
      {error === null ? null : <ErrorNotice error={error} compact={true} />}
    </section>
  );
}

interface Choice {
  readonly value: string;
  readonly label: string;
  readonly help: string;
  readonly change: UserPreferencesChange;
}

/** One setting as radio buttons, each with a line of help; a choice is saved at once. */
function Choices({ legend, name, disabled, options, chosen }: { legend: string; name: string; disabled: boolean; options: readonly Choice[]; chosen: string }) {
  return (
    <FieldGroup legend={legend} className="space-y-2" disabled={disabled}>
      {options.map((option) => (
        <OptionLabel key={option.value} align="start">
          <input
            type="radio"
            name={name}
            value={option.value}
            checked={chosen === option.value}
            onChange={() => {
              void changePreferences(option.change);
            }}
            className="mt-1"
          />
          <span>
            <span className="app-text">{option.label}</span>
            <span className="app-text-muted block text-xs">{option.help}</span>
          </span>
        </OptionLabel>
      ))}
    </FieldGroup>
  );
}
