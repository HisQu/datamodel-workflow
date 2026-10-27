import type { LoadedProcess } from "../../../workflows/data/processCatalogue";
import type { OutputPartReference } from "../../../../api/content/processDefinitions";
import { expandableNodeIds, workflowGraph, type GraphNode, type StepGraphNode } from "../../../workflows/model/workflowGraph";

/**
 * A step of the Thread's Workflow by its progress key (`prepare_subject.expand` inside a
 * sub-workflow), as the Workflow graph identifies it: its own key in the Workflow version
 * that pins it (`stepKey`, `inWorkflow`), how it starts, the pinned step and its bindings.
 */
export type StepInWorkflow = StepGraphNode & {
  readonly progressKey: string;
  /** The name of the Workflow version that pins it (`inWorkflow`); `null` while it can't be read. */
  readonly inWorkflowName: string | null;
  /**
   * Each input slot's producer as the graph resolves it, through sub-workflow exports too:
   * the step by progress key (`fromStep`) and its own output part.
   */
  readonly producers: Readonly<Record<string, OutputPartReference>>;
};

/** Every step, sub-workflows opened, keyed by progress key; the graph is the one owner of these identities. */
export function stepsInWorkflow(process: LoadedProcess): ReadonlyMap<string, StepInWorkflow> {
  const graph = workflowGraph(process.workflow, process.catalogue, expandableNodeIds(process.workflow, process.catalogue));
  const nodes = new Map<string, GraphNode>(graph.nodes.map((node) => [node.id, node]));
  const producers = new Map<string, Record<string, OutputPartReference>>();
  for (const edge of graph.edges) {
    const source = nodes.get(edge.source);
    const target = nodes.get(edge.target);
    const slot = target?.ports.find((port) => port.id === edge.targetPort)?.name;
    const part = source?.ports.find((port) => port.id === edge.sourcePort)?.name;
    // A step's result reaches a later step as a result edge, or from the input band as a read.
    if (edge.kind !== "then" && source?.kind === "step" && source.progressKey !== null && slot !== undefined && part !== undefined) {
      producers.set(edge.target, { ...producers.get(edge.target), [slot]: { fromStep: source.progressKey, part } });
    }
  }
  return new Map(
    graph.nodes.flatMap((node): [string, StepInWorkflow][] =>
      node.kind === "step" && node.progressKey !== null ? [[node.progressKey, { ...node, progressKey: node.progressKey, inWorkflowName: process.catalogue.workflows.get(node.inWorkflow)?.name ?? null, producers: producers.get(node.id) ?? {} }]] : [],
    ),
  );
}
