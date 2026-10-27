import type { LoadedProcess } from "../../../workflows/data/processCatalogue";
import { expandableNodeIds, workflowGraph, type StepGraphNode } from "../../../workflows/model/workflowGraph";

/**
 * A step of the Thread's Workflow by its progress key (`prepare_subject.expand` inside a
 * sub-workflow), as the Workflow graph identifies it: its own key in the Workflow version
 * that pins it (`stepKey`, `inWorkflow`), how it starts, the pinned step and its bindings.
 */
export type StepInWorkflow = StepGraphNode & { readonly progressKey: string };

/** Every step, sub-workflows opened, keyed by progress key; the graph is the one owner of these identities. */
export function stepsInWorkflow(process: LoadedProcess): ReadonlyMap<string, StepInWorkflow> {
  const graph = workflowGraph(process.workflow, process.catalogue, expandableNodeIds(process.workflow, process.catalogue));
  return new Map(
    graph.nodes.flatMap((node): [string, StepInWorkflow][] => (node.kind === "step" && node.progressKey !== null ? [[node.progressKey, { ...node, progressKey: node.progressKey }]] : [])),
  );
}

/** The progress key of a step beside `step` in the same Workflow version, by its own key. */
export function progressKeyBeside(step: StepInWorkflow, stepKey: string): string {
  return step.progressKey.slice(0, step.progressKey.length - step.stepKey.length) + stepKey;
}
