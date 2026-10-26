import { useTranslation } from "react-i18next";
import { WORKFLOW_GRAPH_DENSITIES } from "../../../api/userPreferencesApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { changePreferences, useUserPreferences } from "../../profile/preferences/userPreferences";

/**
 * How much the graph's collapsed cards show, as one choice of three: the user's setting,
 * kept with their account, so the toolbar and Profile change the same value.
 */
export default function DensityControl() {
  const { t } = useTranslation();
  const { preferences, saving, error, status } = useUserPreferences();
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="app-text-muted text-xs" aria-hidden="true">{t("workflows.density.short")}</span>
      <div className="app-page-switcher app-flow-display-tabs flex" role="group" aria-label={t("workflows.density.label")}>
        {WORKFLOW_GRAPH_DENSITIES.map((density) => (
          <button
            key={density}
            type="button"
            aria-pressed={preferences.workflowGraphDensity === density}
            title={t(`workflows.density.help.${density}`)}
            disabled={saving || status === "loading"}
            className="app-page-switcher-button px-2.5 py-1 text-xs"
            onClick={() => {
              void changePreferences({ workflowGraphDensity: density });
            }}
          >
            {t(`workflows.density.options.${density}`)}
          </button>
        ))}
      </div>
      {error === null ? null : <ErrorNotice error={error} compact={true} />}
    </div>
  );
}
