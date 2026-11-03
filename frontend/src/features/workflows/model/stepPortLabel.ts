import type { TFunction } from "i18next";
import { portLabel } from "../graph/nodeText";
import type { GraphNode, GraphPort } from "./workflowGraph";
import { inputLabel } from "../../processAuthoring";

/** A loaded port's declared label, with the graph's wording for older definitions. */
export function stepPortLabel(node: GraphNode | undefined, name: string, direction: GraphPort["direction"], t: TFunction, language?: string): string | null {
  if (node === undefined || (node.kind === "step" && node.step === null) || (node.kind === "sub_workflow" && node.workflow === null)) return null;
  const port = node.ports.find((candidate) => candidate.direction === direction && candidate.name === name);
  if (port === undefined) return null;
  if (direction === "input" && node.kind === "step" && node.step !== null) {
    const label = inputLabel(node.step.definition, name, language);
    if (label !== null) return label;
  }
  return portLabel(node, port, t);
}
