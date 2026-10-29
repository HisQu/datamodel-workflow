import { useTranslation } from "react-i18next";

/** A choice the graph view holds for itself (F76, F59), by its words under `workflows.<kind>`. */
export type GraphViewChoiceKind = "density" | "layout";

/**
 * One of the graph view's own choices, such as how much the cards show or which way the steps
 * run, as a row of buttons. The choice belongs to the view it sits on; Personal preferences hold
 * the default for a view not yet set (F76, F59).
 */
export default function GraphViewChoice<Choice extends string>({ kind, choices, value, onChange }: { kind: GraphViewChoiceKind; choices: readonly Choice[]; value: Choice; onChange: (choice: Choice) => void }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="app-text-muted text-xs" aria-hidden="true">{t(`workflows.${kind}.short`)}</span>
      <div className="app-page-switcher app-flow-display-tabs flex" role="group" aria-label={t(`workflows.${kind}.label`)}>
        {choices.map((option) => (
          <button
            key={option}
            type="button"
            aria-pressed={value === option}
            title={t(`workflows.${kind}.help.${option}`)}
            className="app-page-switcher-button px-2.5 py-1 text-xs"
            onClick={() => {
              onChange(option);
            }}
          >
            {t(`workflows.${kind}.options.${option}`)}
          </button>
        ))}
      </div>
    </div>
  );
}
