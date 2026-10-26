import { useTranslation } from "react-i18next";
import { WORKFLOW_GRAPH_DENSITIES } from "../../api/userPreferencesApi";
import ErrorNotice from "../../errors/ErrorNotice";
import FieldGroup from "../../ui/forms/FieldGroup";
import OptionLabel from "../../ui/forms/OptionLabel";
import { changePreferences, useUserPreferences } from "./preferences/userPreferences";

/** The Workflow graph's density, kept with the account: the same on every device (D14). */
export default function WorkflowViewPreferences() {
  const { t } = useTranslation();
  const { preferences, saving, status, error } = useUserPreferences();
  return (
    <section className="mt-6 space-y-3">
      <h2 className="app-title text-base font-semibold">{t("profile.workflowView.title")}</h2>
      <FieldGroup legend={t("profile.workflowView.density")} className="space-y-2" disabled={saving || status === "loading"}>
        {WORKFLOW_GRAPH_DENSITIES.map((density) => (
          <OptionLabel key={density} align="start">
            <input
              type="radio"
              name="workflowGraphDensity"
              value={density}
              checked={preferences.workflowGraphDensity === density}
              onChange={() => {
                void changePreferences({ workflowGraphDensity: density });
              }}
              className="mt-1"
            />
            <span>
              <span className="app-text">{t(`workflows.density.options.${density}`)}</span>
              <span className="app-text-muted block text-xs">{t(`workflows.density.help.${density}`)}</span>
            </span>
          </OptionLabel>
        ))}
      </FieldGroup>
      <p className="app-help-text text-xs">{t("profile.workflowView.saved")}</p>
      {error === null ? null : <ErrorNotice error={error} compact={true} />}
    </section>
  );
}
