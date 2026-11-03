import type { OutputPartReference, WorkflowDefinition } from "../../../api/content/processDefinitions";
import type { LoadedProcess } from "../data/processCatalogue";
import { nodeAddress } from "../graph/nodeAddress";
import { expandableNodeIds, workflowGraph, type GraphNode, type StepGraphNode, type WorkflowGraph } from "../model/workflowGraph";
import type { ContextSources } from "./loadContextSources";
import { stepContext, type StepContext } from "./stepContext";

/** One step of the shown Workflow in the context map: its graph node, number and context. */
export interface ContextEntry {
  /** The already loaded graph supplies names for the step's inputs and their producers. */
  readonly node: StepGraphNode;
  readonly graph: WorkflowGraph;
  /** The node's ID in the graph, open or closed alike. */
  readonly nodeId: string;
  readonly number: string;
  readonly name: string;
  /** Where the panel opens the step: as its card does (`nodeAddress`), editable in its Workflow. */
  readonly address: string | null;
  readonly context: StepContext | null;
}

/**
 * Every numbered step of the Workflow and its sub-workflows, in run order, with what it
 * reads and puts into context. Steps of an artifact's producing Workflow run in other
 * Threads and are left out, as they are unnumbered.
 */
export function contextEntries(process: LoadedProcess, loaded: ContextSources): ContextEntry[] {
  const graph = openGraph(process);
  const byId = new Map(graph.nodes.map((node) => [node.id, node]));
  return numberedSteps(graph).map((node): ContextEntry => {
    const definition = loaded.definitions.get(node.reference);
    const context = definition === undefined ? null : stepContext(definition, bindingsOf(node, byId, process.workflow), loaded.sources);
    return { node, graph, nodeId: node.id, number: node.number ?? "", name: node.step?.name ?? node.stepKey, address: nodeAddress(node), context };
  });
}

/** The `VersionRef`s of the steps the map shows: the context map reads only these. */
export function numberedStepReferences(process: LoadedProcess): string[] {
  return [...new Set(numberedSteps(openGraph(process)).map((node) => node.reference))];
}

function openGraph(process: LoadedProcess): WorkflowGraph {
  return workflowGraph(process.workflow, process.catalogue, expandableNodeIds(process.workflow, process.catalogue));
}

function numberedSteps(graph: WorkflowGraph): StepGraphNode[] {
  return graph.nodes.filter((node): node is StepGraphNode => node.kind === "step" && node.number !== null);
}

/** The input bindings the step's Workflow gives it. */
function bindingsOf(node: StepGraphNode, byId: ReadonlyMap<string, GraphNode>, root: WorkflowDefinition): Readonly<Record<string, OutputPartReference>> {
  const parent = node.parentId === null ? null : byId.get(node.parentId);
  const workflow = parent === null || parent === undefined ? root : parent.kind === "sub_workflow" ? parent.workflow : null;
  const use = workflow?.steps.find((step) => step.key === node.stepKey);
  return use?.kind === "step" ? use.inputBindings : {};
}
