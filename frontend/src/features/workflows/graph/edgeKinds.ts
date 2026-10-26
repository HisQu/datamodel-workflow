import type { GraphEdgeKind } from "../model/workflowGraph";

/**
 * What each kind of edge means and how it is drawn (P-14, design D14), in one place: the
 * canvas draws its edges from this, and the legend explains them from it, in the read
 * view and the editor alike. The strokes themselves are `app-flow-edge-<kind>` and
 * `app-flow-legend-<kind>` in `workflow-graph.css`.
 */
export interface EdgeKindStyle {
  /** `workflows.legend.<…>`: what the line means. */
  readonly meaning: string;
  /** The arrowhead's size, and its colour. */
  readonly marker: number;
  readonly color: string;
  /** The legend's sample, 40 × 12 px: an output's dot where the edge starts at one, the line, the head. */
  readonly sample: { readonly dot: boolean; readonly line: string; readonly head: string };
}

export const EDGE_KINDS: Readonly<Record<GraphEdgeKind, EdgeKindStyle>> = {
  step_result: { meaning: "workflows.legend.stepResult", marker: 16, color: "var(--app-flow-edge-step)", sample: { dot: true, line: "M9 6H31", head: "M31 2l8 4-8 4z" } },
  read: { meaning: "workflows.legend.read", marker: 14, color: "var(--app-flow-edge-read)", sample: { dot: false, line: "M2 6H32", head: "M32 2.5l7 3.5-7 3.5z" } },
  then: { meaning: "workflows.legend.then", marker: 12, color: "var(--app-flow-edge-then)", sample: { dot: false, line: "M2 6H33", head: "M33 3l6 3-6 3z" } },
};

/** The legend's order: a step's result first, then reads, then "then". */
export const EDGE_KIND_ORDER: readonly GraphEdgeKind[] = ["step_result", "read", "then"];

/** A `then` into a step that runs only on request is dotted, as the step's border is. */
export const ON_REQUEST_MEANING = "workflows.legend.onRequest";

export function edgeClassName(kind: GraphEdgeKind, intoOnRequest: boolean): string {
  return `app-flow-edge app-flow-edge-${kind}${kind === "then" && intoOnRequest ? " app-flow-edge-optional" : ""}`;
}
