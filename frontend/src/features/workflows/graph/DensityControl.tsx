import { useTranslation } from "react-i18next";
import { WORKFLOW_GRAPH_DENSITIES, type WorkflowGraphDensity } from "../../../api/userPreferencesApi";

/**
 * How much the graph's collapsed cards show, as one choice of three. The choice belongs to
 * the view it sits on (F76); Personal preferences hold the default for a view not yet set.
 */
export default function DensityControl({ density, onChange }: { density: WorkflowGraphDensity; onChange: (density: WorkflowGraphDensity) => void }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="app-text-muted text-xs" aria-hidden="true">{t("workflows.density.short")}</span>
      <div className="app-page-switcher app-flow-display-tabs flex" role="group" aria-label={t("workflows.density.label")}>
        {WORKFLOW_GRAPH_DENSITIES.map((option) => (
          <button
            key={option}
            type="button"
            aria-pressed={density === option}
            title={t(`workflows.density.help.${option}`)}
            className="app-page-switcher-button px-2.5 py-1 text-xs"
            onClick={() => {
              onChange(option);
            }}
          >
            {t(`workflows.density.options.${option}`)}
          </button>
        ))}
      </div>
    </div>
  );
}
