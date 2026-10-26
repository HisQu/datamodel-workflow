import { useTranslation } from "react-i18next";
import { EDGE_KIND_ORDER, EDGE_KINDS, ON_REQUEST_MEANING } from "./edgeKinds";

/**
 * What the graph's lines mean (P-14; design D14), drawn with the same strokes as the
 * edges (`edgeKinds`): an earlier step's result into the input it fills, a read or
 * prepared input, a thin "then", and the dotted line of a step that runs only on request.
 * The read view and the editor show the same legend.
 */
export default function GraphLegend() {
  const { t } = useTranslation();
  return (
    <ul className="app-flow-legend" aria-label={t("workflows.legend.label")}>
      {EDGE_KIND_ORDER.map((kind) => {
        const { meaning, sample } = EDGE_KINDS[kind];
        return (
          <li key={kind}>
            <svg width="40" height="12" aria-hidden="true">
              {sample.dot ? <circle className="app-flow-legend-dot" cx="5" cy="6" r="3.5" /> : null}
              <path className={`app-flow-legend-${kind}`} d={sample.line} />
              <path className={`app-flow-legend-head-${kind}`} d={sample.head} />
            </svg>
            {t(meaning)}
          </li>
        );
      })}
      <li>
        <span className="app-chip app-flow-optional-chip px-1.5 py-0 text-[11px]">{t("workflows.node.onRequest")}</span>
        {t(ON_REQUEST_MEANING)}
      </li>
    </ul>
  );
}
