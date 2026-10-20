import {
  itemIdOf,
  targetKey,
  type ArtifactSummary,
  type NamedItem,
  type OutputPartReference,
  type ProcessCatalogue,
  type SelectorRead,
  type StepSummary,
  type WorkflowDefinition,
  type WorkflowDefinitionStep,
  type WorkflowStepStart,
} from "../../../api/content/processDefinitions";

/**
 * The Workflow view's graph, as plain data (processes.md P-14). The main pipeline is one
 * row; input steps, sub-workflows and artifact sources stay collapsed until the user
 * expands them, so the default view is the pipeline and each input opens to its actual
 * complexity. Item selections (a label list, the competency questions, few-shot examples)
 * sit with the inputs too. React Flow only draws what this returns; positions come from
 * `graphLayout`.
 *
 * Node IDs of steps are the runner's flattened keys (`<outer key>.<inner key>`, P-13), so a
 * Thread's step progress lands on the right node. Nodes inside an artifact's producing
 * Workflow belong to another Thread and carry no progress key.
 *
 * Steps are numbered by their place in their Workflow, in run order, and a sub-workflow's
 * steps within it: `1`, `1.1`, `2`. The list view and a Thread's step list use the same
 * numbers (`stepNumbers`). Steps of an artifact's producing Workflow are not numbered.
 */

/** Which row of its level a node sits in: the pipeline, or the inputs above it. */
export type GraphBand = "main" | "input";

interface GraphNodeBase {
  readonly id: string;
  /** The expanded node it is drawn inside, or `null` at the top level. */
  readonly parentId: string | null;
  readonly band: GraphBand;
  /** 0 at the top level. */
  readonly depth: number;
}

export interface StepGraphNode extends GraphNodeBase {
  readonly kind: "step";
  readonly stepKey: string;
  /** The key of the step in a Thread's progress, or `null` outside the Thread's Workflow. */
  readonly progressKey: string | null;
  /** Its place in the Workflow, such as `2` or `1.1`; `null` outside the Workflow shown. */
  readonly number: string | null;
  readonly start: WorkflowStepStart;
  readonly reference: string;
  /** `null` when the step version could not be read. */
  readonly step: StepSummary | null;
}

export interface SubWorkflowGraphNode extends GraphNodeBase {
  readonly kind: "sub_workflow";
  readonly stepKey: string;
  readonly progressKey: string | null;
  readonly number: string | null;
  readonly reference: string;
  /** `null` when the Workflow version could not be read. */
  readonly workflow: WorkflowDefinition | null;
  readonly expandable: boolean;
  readonly expanded: boolean;
}

export interface ArtifactGraphNode extends GraphNodeBase {
  readonly kind: "artifact";
  /** The `targetKey` of the read: an item ID, a `VersionRef` or a role. */
  readonly item: string;
  readonly artifact: ArtifactSummary;
  /** The Workflow version that made the artifact, or that has a step proposing it. */
  readonly producer: WorkflowDefinition | null;
  /**
   * `made`: a run of `producer` made the version shown; `declared`: the version was made
   * by hand, and `producer` has a step that proposes it; `null` without a producer.
   */
  readonly producedBy: "made" | "declared" | null;
  readonly expandable: boolean;
  readonly expanded: boolean;
}

/** Selectors drawn as a source of their own: they pick items of a kind, not one artifact. */
export const SELECTION_KINDS = ["label_list", "competency_questions", "few_shot_examples"] as const;
export type SelectionKind = (typeof SELECTION_KINDS)[number];

export interface SelectionGraphNode extends GraphNodeBase {
  readonly kind: "selection";
  readonly selector: SelectionKind;
  /** The item it names, such as the label list; `null` for one over the whole model version. */
  readonly item: NamedItem | null;
  readonly expandable: false;
  readonly expanded: false;
}

export type GraphNode = StepGraphNode | SubWorkflowGraphNode | ArtifactGraphNode | SelectionGraphNode;

/**
 * `sequence`: the pipeline's order; `data`: an input binding; `artifact`: an artifact read;
 * `selection`: an item selection read.
 */
export type GraphEdgeKind = "sequence" | "data" | "artifact" | "selection";

export interface GraphEdge {
  readonly id: string;
  readonly source: string;
  readonly target: string;
  readonly kind: GraphEdgeKind;
  /**
   * `flow`: left to right along the pipeline; `feed`: down from an input, which sits above
   * what it feeds; `skip`: under the pipeline, from a step to a later one that is not next.
   */
  readonly route: "flow" | "feed" | "skip";
  /** The input slots or selector inputs it fills; empty for `sequence`. */
  readonly inputs: readonly string[];
}

export interface WorkflowGraph {
  /** Parents before their children, as React Flow needs. */
  readonly nodes: readonly GraphNode[];
  readonly edges: readonly GraphEdge[];
}

/** Separates a sub-workflow's key from its steps' keys, as the runner flattens them (P-13). */
export const FLATTENED_KEY_SEPARATOR = ".";

/** Starts the IDs of nodes inside an artifact's producing Workflow. */
const PRODUCER_SEPARATOR = "/";

interface Level {
  readonly prefix: string;
  readonly parentId: string | null;
  readonly depth: number;
  /** Prefix of the progress keys at this level, or `null` outside the Thread's Workflow. */
  readonly progressPrefix: string | null;
  /** Prefix of the step numbers at this level, or `null` where steps are not numbered. */
  readonly numberPrefix: string | null;
  /** The Workflow references on the way here: one met again is not expanded (no cycles). */
  readonly ancestry: ReadonlySet<string>;
}

interface GraphBuilder {
  readonly catalogue: ProcessCatalogue;
  readonly expanded: ReadonlySet<string>;
  readonly nodes: GraphNode[];
  readonly edges: Map<string, GraphEdge>;
}

/** The node that delivers a part of a step at one level: an inner step once expanded. */
type OutputNodeOf = (stepKey: string, part: string) => string | null;

/**
 * The graph of `workflow`, with the nodes in `expanded` (node IDs) opened in place.
 * Unknown IDs in `expanded` are ignored, so a stored expansion survives new versions.
 */
export function workflowGraph(workflow: WorkflowDefinition, catalogue: ProcessCatalogue, expanded: ReadonlySet<string>): WorkflowGraph {
  const builder: GraphBuilder = { catalogue, expanded, nodes: [], edges: new Map() };
  addLevel(builder, workflow, { prefix: "", parentId: null, depth: 0, progressPrefix: "", numberPrefix: "", ancestry: new Set([workflow.reference]) });
  return { nodes: builder.nodes, edges: [...builder.edges.values()] };
}

/** The IDs of every node that can be expanded with everything else open: "expand all". */
export function expandableNodeIds(workflow: WorkflowDefinition, catalogue: ProcessCatalogue): ReadonlySet<string> {
  const opened = new Set<string>();
  for (;;) {
    const graph = workflowGraph(workflow, catalogue, opened);
    const closed = graph.nodes.filter((node) => node.kind !== "step" && node.expandable && !node.expanded);
    if (closed.length === 0) {
      return opened;
    }
    for (const node of closed) {
      opened.add(node.id);
    }
  }
}

/** Each step's number by its progress key, for a Thread's step list. */
export function stepNumbers(workflow: WorkflowDefinition, catalogue: ProcessCatalogue): ReadonlyMap<string, string> {
  const graph = workflowGraph(workflow, catalogue, expandableNodeIds(workflow, catalogue));
  return new Map(
    graph.nodes.flatMap((node): [string, string][] => (node.kind === "step" && node.progressKey !== null && node.number !== null ? [[node.progressKey, node.number]] : [])),
  );
}

/** The Workflow step key a node stands for; `null` for an artifact or a selection. */
export function stepKeyOf(node: GraphNode): string | null {
  return node.kind === "step" || node.kind === "sub_workflow" ? node.stepKey : null;
}

function addLevel(builder: GraphBuilder, workflow: WorkflowDefinition, level: Level): OutputNodeOf {
  const hasMainStep = workflow.steps.some((step) => step.role === "main");
  // A Workflow of input steps only is drawn as its own pipeline.
  const bandOf = (step: WorkflowDefinitionStep): GraphBand => (!hasMainStep || step.role === "main" ? "main" : "input");
  const outputs = new Map<string, (part: string) => string>();

  workflow.steps.forEach((step, index) => {
    const number = level.numberPrefix === null ? null : `${level.numberPrefix}${String(index + 1)}`;
    outputs.set(step.key, addStepNode(builder, step, bandOf(step), level, number));
  });
  addSourceNodes(builder, workflow, level);

  const outputNodeOf: OutputNodeOf = (stepKey, part) => outputs.get(stepKey)?.(part) ?? null;
  addSequenceEdges(builder, workflow.steps.filter((step) => bandOf(step) === "main"), level);
  const stepsByKey = new Map(workflow.steps.map((step) => [step.key, step]));
  const previousMainKey = previousMainKeys(workflow.steps, bandOf);
  for (const step of workflow.steps) {
    for (const [slot, binding] of Object.entries(step.kind === "step" ? step.inputBindings : {})) {
      const fromStep = stepsByKey.get(binding.fromStep);
      const source = outputNodeOf(binding.fromStep, binding.part);
      // The sequence edge already shows a binding to the step just before in the pipeline.
      if (fromStep === undefined || source === null || previousMainKey.get(step.key) === binding.fromStep) {
        continue;
      }
      const route = bandOf(fromStep) === "input" ? "feed" : bandOf(step) === "main" ? "skip" : "flow";
      addEdge(builder, "data", source, level.prefix + step.key, route, slot);
    }
  }
  return outputNodeOf;
}

function addStepNode(builder: GraphBuilder, step: WorkflowDefinitionStep, band: GraphBand, level: Level, number: string | null): (part: string) => string {
  const id = level.prefix + step.key;
  const progressKey = level.progressPrefix === null ? null : level.progressPrefix + step.key;
  const common = { id, parentId: level.parentId, band, depth: level.depth, stepKey: step.key, progressKey, number };
  if (step.kind === "step") {
    builder.nodes.push({ ...common, kind: "step", start: step.start, reference: step.step, step: builder.catalogue.steps.get(step.step) ?? null });
    return () => id;
  }
  const inner = builder.catalogue.workflows.get(step.workflow) ?? null;
  const expandable = inner !== null && !level.ancestry.has(inner.reference);
  const expanded = expandable && builder.expanded.has(id);
  builder.nodes.push({ ...common, kind: "sub_workflow", reference: step.workflow, workflow: inner, expandable, expanded });
  if (inner === null || !expanded) {
    return () => id;
  }
  const innerOutputOf = addLevel(builder, inner, {
    prefix: id + FLATTENED_KEY_SEPARATOR,
    parentId: id,
    depth: level.depth + 1,
    progressPrefix: progressKey === null ? null : progressKey + FLATTENED_KEY_SEPARATOR,
    numberPrefix: number === null ? null : number + FLATTENED_KEY_SEPARATOR,
    ancestry: new Set([...level.ancestry, inner.reference]),
  });
  return (part) => exportedOutput(inner.exports[part], innerOutputOf) ?? id;
}

function exportedOutput(exported: OutputPartReference | undefined, innerOutputOf: OutputNodeOf): string | null {
  return exported === undefined ? null : innerOutputOf(exported.fromStep, exported.part);
}

/**
 * One node per source a level's steps read, after the steps, with an edge to each reader:
 * each artifact a selector names, and each item selection.
 */
function addSourceNodes(builder: GraphBuilder, workflow: WorkflowDefinition, level: Level): void {
  const added = new Set<string>();
  for (const step of workflow.steps) {
    const summary = step.kind === "step" ? builder.catalogue.steps.get(step.step) : undefined;
    for (const read of summary?.selectorReads ?? []) {
      for (const source of sourcesOf(read, builder.catalogue)) {
        const id = level.prefix + source.id;
        if (!added.has(id)) {
          added.add(id);
          addSourceNode(builder, id, source, level);
        }
        addEdge(builder, source.kind, id, level.prefix + step.key, "feed", read.input);
      }
    }
  }
}

type Source =
  | { readonly kind: "artifact"; readonly id: string; readonly item: string; readonly artifact: ArtifactSummary }
  | { readonly kind: "selection"; readonly id: string; readonly selector: SelectionKind; readonly item: NamedItem | null };

function sourcesOf(read: SelectorRead, catalogue: ProcessCatalogue): Source[] {
  const keys = read.targets.map(targetKey);
  const selection = SELECTION_KINDS.find((kind) => kind === read.selector);
  if (selection !== undefined) {
    const item = keys.map((key) => catalogue.namedItems.get(key)).find((named) => named !== undefined) ?? null;
    return [{ kind: "selection", id: `selection:${selection}:${keys.join(",")}`, selector: selection, item }];
  }
  return keys.flatMap((key): Source[] => {
    const artifact = catalogue.artifacts.get(key);
    return artifact === undefined ? [] : [{ kind: "artifact", id: `artifact:${key}`, item: key, artifact }];
  });
}

function addSourceNode(builder: GraphBuilder, id: string, source: Source, level: Level): void {
  const common = { id, parentId: level.parentId, band: "input" as const, depth: level.depth };
  if (source.kind === "selection") {
    builder.nodes.push({ ...common, kind: "selection", selector: source.selector, item: source.item, expandable: false, expanded: false });
    return;
  }
  const { artifact } = source;
  const { workflows, declaredProducers } = builder.catalogue;
  const made = artifact.madeBy === null ? null : (workflows.get(artifact.madeBy.workflow) ?? null);
  const declaredReference = artifact.madeBy === null ? declaredProducers.get(itemIdOf(artifact.reference)) : undefined;
  const declared = declaredReference === undefined ? null : (workflows.get(declaredReference) ?? null);
  const producer = made ?? declared;
  const producedBy = made !== null ? "made" : declared !== null ? "declared" : null;
  const expandable = producer !== null && !level.ancestry.has(producer.reference);
  const expanded = expandable && builder.expanded.has(id);
  builder.nodes.push({ ...common, kind: "artifact", item: source.item, artifact, producer, producedBy, expandable, expanded });
  if (producer !== null && expanded) {
    addLevel(builder, producer, {
      prefix: id + PRODUCER_SEPARATOR,
      parentId: id,
      depth: level.depth + 1,
      progressPrefix: null,
      numberPrefix: null,
      ancestry: new Set([...level.ancestry, producer.reference]),
    });
  }
}

function addSequenceEdges(builder: GraphBuilder, mainSteps: readonly WorkflowDefinitionStep[], level: Level): void {
  mainSteps.forEach((step, index) => {
    const next = mainSteps[index + 1];
    if (next !== undefined) {
      addEdge(builder, "sequence", level.prefix + step.key, level.prefix + next.key, "flow", null);
    }
  });
}

/** Each main step's predecessor in the pipeline. */
function previousMainKeys(steps: readonly WorkflowDefinitionStep[], bandOf: (step: WorkflowDefinitionStep) => GraphBand): ReadonlyMap<string, string> {
  const previous = new Map<string, string>();
  let last: string | null = null;
  for (const step of steps) {
    if (bandOf(step) !== "main") {
      continue;
    }
    if (last !== null) {
      previous.set(step.key, last);
    }
    last = step.key;
  }
  return previous;
}

/** Edges between the same two nodes of one kind are one edge listing every input it fills. */
function addEdge(builder: GraphBuilder, kind: GraphEdge["kind"], source: string, target: string, route: GraphEdge["route"], input: string | null): void {
  const id = `${kind}:${source}->${target}`;
  const existing = builder.edges.get(id);
  const inputs = input === null ? [] : [input];
  builder.edges.set(id, existing === undefined ? { id, source, target, kind, route, inputs } : { ...existing, inputs: [...existing.inputs, ...inputs] });
}
