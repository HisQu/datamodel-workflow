import { useTranslation } from "react-i18next";

/**
 * What the graph's lines mean (P-14; design D14), drawn with the same strokes as the
 * edges: an earlier step's result into the input it fills, a read or prepared input, a
 * thin "then", and the dotted line of a step that runs only on request.
 */
export default function GraphLegend() {
  const { t } = useTranslation();
  return (
    <ul className="app-flow-legend" aria-label={t("workflows.legend.label")}>
      <li>
        <svg width="40" height="12" aria-hidden="true">
          <circle className="app-flow-legend-dot" cx="5" cy="6" r="3.5" />
          <path className="app-flow-legend-step_result" d="M9 6H31" />
          <path className="app-flow-legend-head-step_result" d="M31 2l8 4-8 4z" />
        </svg>
        {t("workflows.legend.stepResult")}
      </li>
      <li>
        <svg width="40" height="12" aria-hidden="true">
          <path className="app-flow-legend-read" d="M2 6H32" />
          <path className="app-flow-legend-head-read" d="M32 2.5l7 3.5-7 3.5z" />
        </svg>
        {t("workflows.legend.read")}
      </li>
      <li>
        <svg width="40" height="12" aria-hidden="true">
          <path className="app-flow-legend-then" d="M2 6H33" />
          <path className="app-flow-legend-head-then" d="M33 3l6 3-6 3z" />
        </svg>
        {t("workflows.legend.then")}
      </li>
      <li>
        <span className="app-chip app-flow-optional-chip px-1.5 py-0 text-[11px]">{t("workflows.node.onRequest")}</span>
        {t("workflows.legend.onRequest")}
      </li>
    </ul>
  );
}
