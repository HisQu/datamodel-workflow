import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { CARD } from "../model/cardGeometry";
import type { GraphEdgeKind } from "../model/workflowGraph";
import { EDGE_KIND_ORDER, EDGE_KINDS } from "./edgeKinds";
import { OptionalChip } from "./NodeControls";
import { InputTab, PortMark, PortType } from "./NodePorts";
import { EdgeLine } from "./PortEdge";

/**
 * What every mark on the graph means (P-14, D14; F40, R-10's eight samples): the three
 * edges and the dotted line into a step that waits for Run, an input's required and
 * optional outline, the data type in words, and the hollow output no later step uses.
 * Each sample is drawn by the canvas's own components (`EdgeLine`, `PortMark`,
 * `InputTab`, `PortType`), with a port at both ends of every data line, so the legend
 * shows exactly what the canvas does. One rule beneath; each sample's meaning on request.
 * The read view and the editor show the same legend.
 */

/** `workflows.legend.samples.<key>` and `workflows.legend.meanings.<key>`. */
type SampleKey = "passesResult" | "readsSaved" | "then" | "waitsForRun" | "required" | "optional" | "dataType" | "unused";

/** The strip a sample is drawn on (`app-flow-legend-sample`), and where its ends sit. */
const STRIP = { width: 64, height: 22, from: 6, to: 58 } as const;

export default function GraphLegend() {
  const { t } = useTranslation();
  const samples: readonly { readonly key: SampleKey; readonly sample: ReactNode }[] = [
    ...EDGE_KIND_ORDER.map((kind) => ({ key: EDGE_KINDS[kind].sample, sample: <LineSample kind={kind} waitsForRun={false} /> })),
    { key: "waitsForRun", sample: <><LineSample kind="then" waitsForRun={true} /><OptionalChip text={t("workflows.node.onRequest")} /></> },
    { key: "required", sample: <PortMark mark={{ direction: "input", need: "required" }} /> },
    { key: "optional", sample: <PortMark mark={{ direction: "input", need: "optional" }} /> },
    { key: "dataType", sample: <PortType text={t("threads.toolTurn.valueKinds.annotations")} /> },
    { key: "unused", sample: <PortMark mark={{ direction: "output", used: false, read: false }} /> },
  ];
  return (
    <div className="app-flow-legend-block">
      <ul className="app-flow-legend" aria-label={t("workflows.legend.label")}>
        {samples.map(({ key, sample }) => (
          <li key={key} title={t(`workflows.legend.meanings.${key}`)}>
            {sample}
            {t(`workflows.legend.samples.${key}`)}
          </li>
        ))}
      </ul>
      <p className="app-flow-legend-rule">{t("workflows.legend.rule")}</p>
      <details className="app-flow-legend-help">
        <summary className="cursor-pointer">{t("workflows.legend.help")}</summary>
        <dl>
          {samples.map(({ key }) => (
            <div key={key} className="contents">
              <dt className="app-title">{t(`workflows.legend.samples.${key}`)}</dt>
              <dd>{t(`workflows.legend.meanings.${key}`)}</dd>
            </div>
          ))}
        </dl>
      </details>
    </div>
  );
}

/**
 * One edge from end to end, ending where the canvas ends it. A result runs from an
 * output's mark into an input row's circle; a read runs from an input card's output down
 * into a tab on the next card's top edge; a "then" runs from one card's edge to the next.
 */
function LineSample({ kind, waitsForRun }: { kind: GraphEdgeKind; waitsForRun: boolean }) {
  const { width, height, from, to } = STRIP;
  const middle = height / 2;
  let ends: ReactNode;
  let d: string;
  switch (kind) {
    case "step_result":
      ends = (
        <>
          <Placed x={from} y={middle}><PortMark mark={{ direction: "output", used: true, read: false }} /></Placed>
          <Placed x={to} y={middle}><PortMark mark={{ direction: "input", need: "required" }} /></Placed>
        </>
      );
      // From the output's centre to just outside the input's circle, as `cardGeometry` anchors it.
      d = `M${String(from)} ${String(middle)}H${String(to - CARD.dotRadius)}`;
      break;
    case "read":
      ends = (
        <>
          <Placed x={from} y={4}><PortMark mark={{ direction: "output", used: true, read: true }} /></Placed>
          <InputTab need="required" style={{ left: to - 9, top: height - 9, width: 18, height: 9 }} />
        </>
      );
      d = `M${String(from)} 4H${String(to - 8)}Q${String(to)} 4 ${String(to)} ${String(height - 9)}`;
      break;
    case "then":
      ends = (
        <>
          <span className="app-flow-legend-card" style={{ left: from - 5, top: middle - 9 }} />
          <span className="app-flow-legend-card" style={{ left: to - 5, top: middle - 9 }} />
        </>
      );
      d = `M${String(from + 5)} ${String(middle)}H${String(to - 5)}`;
      break;
  }
  return (
    <span className="app-flow-legend-sample" aria-hidden="true">
      {ends}
      <svg width={width} height={height} focusable="false">
        <EdgeLine d={d} kind={kind} waitsForRun={waitsForRun} />
      </svg>
    </span>
  );
}

/** A port's mark centred on (`x`, `y`) of the strip. */
function Placed({ x, y, children }: { x: number; y: number; children: ReactNode }) {
  return (
    <span className="absolute grid -translate-x-1/2 -translate-y-1/2 place-items-center" style={{ left: x, top: y }}>
      {children}
    </span>
  );
}
