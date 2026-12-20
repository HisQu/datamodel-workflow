import { describe, expect, it } from "vitest";
import type { WorkflowDefinition } from "../../../api/content/processDefinitions";
import type { StepAttempt, ThreadDetail } from "../../../api/threads/liveMessages";
import { graphRun } from "./graphRun";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  CORPUS_DESCRIPTION,
  fixtureCatalogue,
  fixtureWorkflow,
  GUIDELINE,
  GUIDELINE_ITEM,
  LABEL_LIST,
  PREPARE_SUBJECT,
} from "./processFixtures";
import {
  expandableNodeIds,
  isSourceNode,
  stepNumbers,
  workflowGraph,
  type GraphEdge,
  type GraphNode,
  type WorkflowGraph,
} from "./workflowGraph";

const ARTIFACT_NODE = `artifact:${GUIDELINE_ITEM}`;
const CORPUS_NODE = "artifact:role:corpus_description";
const LABELS_NODE = "selection:label_list:role:label_list";
const QUESTIONS_NODE = "selection:competency_questions:";
const annotateAndModel = fixtureWorkflow(ANNOTATE_AND_MODEL);

function ids(nodes: readonly GraphNode[]) {
  return nodes.map((node) => node.id);
}

/** Edges of one kind as `source.port -> target.port (route)`. */
function edges(graph: WorkflowGraph, kind: GraphEdge["kind"]): string[] {
  return graph.edges
    .filter((edge) => edge.kind === kind)
    .map(
      (edge) =>
        `${edge.source}.${String(edge.sourcePort)} -> ${edge.target}.${String(edge.targetPort)} (${edge.route})`,
    );
}

function ports(graph: WorkflowGraph, id: string): string[] {
  return (graph.nodes.find((node) => node.id === id)?.ports ?? []).map((port) => `${port.id} ${port.side}`);
}

describe("workflowGraph", () => {
  it("shows the main pipeline in order, a sub-workflow on it as a collapsed group, and every input collapsed by default (F61)", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    expect(ids(graph.nodes.filter((node) => node.band === "main"))).toEqual([
      "prepare_subject",
      "annotate",
      "review_annotations",
      "propose",
      "check",
      "assess",
    ]);
    expect(ids(graph.nodes.filter((node) => node.band === "input"))).toEqual([
      ARTIFACT_NODE,
      CORPUS_NODE,
      LABELS_NODE,
      QUESTIONS_NODE,
    ]);
    expect(graph.nodes.every((node) => node.parentId === null)).toBe(true);
  });

  it("draws one edge per input, from a named output to the input it fills", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    expect(edges(graph, "step_result")).toEqual([
      "prepare_subject.out:expanded -> annotate.in:expanded (flow)",
      "annotate.out:result -> review_annotations.in:annotations (flow)",
      // `propose` reads `annotate`, which is not just before it: under the row.
      "annotate.out:result -> propose.in:annotations (skip)",
      "review_annotations.out:result -> propose.in:decision (flow)",
      "propose.out:result -> check.in:change_set (flow)",
    ]);
    expect(edges(graph, "read")).toEqual([
      `${ARTIFACT_NODE}.out:out -> annotate.in:guideline (feed)`,
      `${CORPUS_NODE}.out:out -> annotate.in:corpus (feed)`,
      `${LABELS_NODE}.out:out -> annotate.in:labels (feed)`,
      `${CORPUS_NODE}.out:out -> propose.in:corpus (feed)`,
      `${QUESTIONS_NODE}.out:out -> propose.in:questions (feed)`,
    ]);
  });

  it("draws a thin then between pipeline steps that pass nothing", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    expect(edges(graph, "then")).toEqual(["check.null -> assess.null (flow)"]);
  });

  it("names the ports of each card: inputs from above on top, from the pipeline on the left", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    expect(ports(graph, "annotate")).toEqual([
      "in:guideline top",
      "in:corpus top",
      "in:labels top",
      "in:expanded left",
      "out:result right",
    ]);
    expect(ports(graph, "propose")).toEqual([
      "in:corpus top",
      "in:questions top",
      "in:annotations left",
      "in:decision left",
      "out:result right",
    ]);
    expect(ports(graph, "prepare_subject")).toEqual(["out:expanded right"]);
    // A collapsed sub-workflow gives what its inner step gives (F61): no "Type not declared".
    expect(graph.nodes.find((node) => node.id === "prepare_subject")?.ports[0]?.kinds).toEqual(["text_units"]);
    expect(ports(graph, LABELS_NODE)).toEqual(["out:out bottom"]);
  });

  it("gives a collapsed sub-workflow's export the kinds of its step through a nested sub-workflow too (P-13)", () => {
    // As the library's Modelling mode runs Annotation mode, whose `expanded` is the export of
    // its own "Prepare the entry": the card says Text units, not "Type not declared".
    const annotation: WorkflowDefinition = {
      reference: "0192f0e2-aaaa-7000-8000-0000000000a1@c0ffeea",
      name: "Annotation mode",
      description: "",
      exports: { expanded: { fromStep: "prepare_subject", part: "expanded" } },
      steps: [
        {
          kind: "workflow",
          key: "prepare_subject",
          role: "input",
          workflow: PREPARE_SUBJECT,
          inputBindings: {},
          definitions: {},
        },
      ],
    };
    const modelling: WorkflowDefinition = {
      ...annotation,
      reference: "0192f0e2-aaaa-7000-8000-0000000000a2@c0ffeeb",
      name: "Modelling mode",
      exports: {},
      steps: [
        {
          kind: "workflow",
          key: "annotation",
          role: "main",
          workflow: annotation.reference,
          inputBindings: {},
          definitions: {},
        },
      ],
    };
    const catalogue = fixtureCatalogue();
    const graph = workflowGraph(
      modelling,
      { ...catalogue, workflows: new Map([...catalogue.workflows, [annotation.reference, annotation]]) },
      new Set(),
    );
    expect(
      graph.nodes.find((node) => node.id === "annotation")?.ports.find((port) => port.id === "out:expanded")?.kinds,
    ).toEqual(["text_units"]);
  });

  it("marks an output no later step uses, and shows an agent's answer only where it is used", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    const check = graph.nodes.find((node) => node.id === "check");
    // The tool's own output, from its interface; nothing reads it.
    expect(check?.ports.find((port) => port.id === "out:report")).toMatchObject({
      connected: false,
      kinds: ["check_report"],
    });
    const review = graph.nodes.find((node) => node.id === "review_annotations");
    expect(review?.ports.find((port) => port.id === "out:comment")).toMatchObject({ connected: false });
    expect(graph.nodes.find((node) => node.id === "assess")?.ports.some((port) => port.name === "answer")).toBe(false);
  });

  it("expands a sub-workflow in place with flattened keys, and binds through its export", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set(["prepare_subject"]));
    const inner = graph.nodes.find((node) => node.id === "prepare_subject.expand");
    expect(inner).toMatchObject({
      kind: "step",
      parentId: "prepare_subject",
      depth: 1,
      progressKey: "prepare_subject.expand",
    });
    expect(ids(graph.nodes).indexOf("prepare_subject")).toBeLessThan(
      ids(graph.nodes).indexOf("prepare_subject.expand"),
    );
    expect(graph.edges.find((edge) => edge.targetPort === "in:expanded")).toMatchObject({
      kind: "step_result",
      source: "prepare_subject.expand",
      sourcePort: "out:expanded",
      route: "flow",
    });
  });

  it("opens an artifact source to its producing Workflow, outside the Thread's progress", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set([ARTIFACT_NODE]));
    const artifact = graph.nodes.find((node) => node.id === ARTIFACT_NODE);
    expect(artifact).toMatchObject({ kind: "artifact", expanded: true, producer: { reference: BUILD_GUIDELINE } });
    const render = graph.nodes.find((node) => node.parentId === ARTIFACT_NODE);
    expect(render).toMatchObject({ kind: "step", stepKey: "render", progressKey: null });
  });

  it("draws item selections as sources: a named label list, and the questions of the content version", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    expect(graph.nodes.find((node) => node.id === LABELS_NODE)).toMatchObject({
      kind: "selection",
      selector: { kind: "label_list" },
      item: LABEL_LIST,
      count: 14,
      expandable: false,
    });
    expect(graph.nodes.find((node) => node.id === QUESTIONS_NODE)).toMatchObject({
      kind: "selection",
      selector: { kind: "competency_questions" },
      item: null,
      count: 4,
    });
    // draws an item other than an artifact that a role names as an input.
    {
      const named = {
        reference: "0192f0e2-bbbb-7000-8000-000000000012@d00d004",
        name: "Corpus notes",
        kind: "skill",
        labelCount: null,
      };
      const catalogue = fixtureCatalogue({
        artifacts: new Map([[GUIDELINE_ITEM, GUIDELINE]]),
        namedItems: new Map([
          ["role:label_list", LABEL_LIST],
          ["role:corpus_description", named],
        ]),
      });
      const graph = workflowGraph(annotateAndModel, catalogue, new Set());
      expect(graph.nodes.find((node) => node.id === "item:role:corpus_description")).toMatchObject({
        kind: "item",
        item: named,
        band: "input",
      });
      expect(edges(graph, "read")).toContain("item:role:corpus_description.out:out -> propose.in:corpus (feed)");
    }
  });

  it("draws the ontology terms a step reads as an input of their own", () => {
    const graph = workflowGraph(fixtureWorkflow(BUILD_GUIDELINE), fixtureCatalogue(), new Set());
    expect(graph.nodes.find((node) => node.kind === "terms")).toMatchObject({
      id: "terms:class:",
      band: "input",
      modules: [],
      selector: { term_kinds: ["class"] },
    });
    expect(edges(graph, "read")).toContain("terms:class:.out:out -> render.in:terms (feed)");
  });

  it("opens an artifact made by hand to the Workflow that declares it proposes it", () => {
    const catalogue = fixtureCatalogue({
      artifacts: new Map([
        [GUIDELINE_ITEM, { ...GUIDELINE, madeBy: null }],
        ["role:corpus_description", CORPUS_DESCRIPTION],
      ]),
      declaredProducers: new Map([[GUIDELINE_ITEM, BUILD_GUIDELINE]]),
    });
    const graph = workflowGraph(annotateAndModel, catalogue, new Set([ARTIFACT_NODE]));
    expect(graph.nodes.find((node) => node.id === ARTIFACT_NODE)).toMatchObject({
      producedBy: "declared",
      producer: { reference: BUILD_GUIDELINE },
      expanded: true,
    });
    expect(graph.nodes.find((node) => node.id === CORPUS_NODE)).toMatchObject({ producedBy: null, expandable: false });
  });

  it("numbers steps in run order, a sub-workflow's within it, and not those of another Workflow", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set(["prepare_subject", ARTIFACT_NODE]));
    const numberOf = (id: string) => graph.nodes.find((node) => node.id === id);
    expect(numberOf("prepare_subject")).toMatchObject({ number: "1" });
    expect(numberOf("prepare_subject.expand")).toMatchObject({ number: "1.1" });
    expect(numberOf("annotate")).toMatchObject({ number: "2" });
    expect(numberOf("assess")).toMatchObject({ number: "6" });
    expect(graph.nodes.find((node) => node.parentId === ARTIFACT_NODE)).toMatchObject({
      stepKey: "render",
      number: null,
    });
    // gives a Thread's step list the graph's numbers by progress key.
    expect([...stepNumbers(annotateAndModel, fixtureCatalogue())]).toEqual([
      ["prepare_subject.expand", "1.1"],
      ["annotate", "2"],
      ["review_annotations", "3"],
      ["propose", "4"],
      ["check", "5"],
      ["assess", "6"],
    ]);
  });

  it("keeps unreadable items as unresolved nodes that cannot expand", () => {
    const catalogue = fixtureCatalogue({ workflows: new Map([[ANNOTATE_AND_MODEL, annotateAndModel]]) });
    const graph = workflowGraph(annotateAndModel, catalogue, new Set(["prepare_subject", ARTIFACT_NODE]));
    expect(graph.nodes.find((node) => node.id === "prepare_subject")).toMatchObject({
      workflow: null,
      expandable: false,
      expanded: false,
    });
    expect(graph.nodes.find((node) => node.id === ARTIFACT_NODE)).toMatchObject({ producer: null, expandable: false });
    expect(graph.nodes.some((node) => node.parentId !== null)).toBe(false);
  });

  it("does not expand a Workflow inside itself", () => {
    const looping: WorkflowDefinition = {
      ...fixtureWorkflow(PREPARE_SUBJECT),
      steps: [
        { kind: "workflow", key: "again", role: "main", workflow: PREPARE_SUBJECT, inputBindings: {}, definitions: {} },
      ],
    };
    const catalogue = fixtureCatalogue({ workflows: new Map([[PREPARE_SUBJECT, looping]]) });
    expect(workflowGraph(looping, catalogue, new Set(["again"])).nodes).toMatchObject([
      { id: "again", expandable: false, expanded: false },
    ]);
    expect(expandableNodeIds(looping, catalogue).size).toBe(0);
  });

  it("draws a Workflow of input steps only as its own pipeline", () => {
    const inputsOnly: WorkflowDefinition = {
      ...annotateAndModel,
      steps: annotateAndModel.steps.map((step) => ({ ...step, role: "input" as const })),
    };
    const graph = workflowGraph(inputsOnly, fixtureCatalogue(), new Set());
    expect(
      graph.nodes
        .filter((node) => node.kind === "step" || node.kind === "sub_workflow")
        .every((node) => node.band === "main"),
    ).toBe(true);
  });

  it("lists every expandable node for 'expand all'", () => {
    expect([...expandableNodeIds(annotateAndModel, fixtureCatalogue())].sort()).toEqual(
      [ARTIFACT_NODE, "prepare_subject"].sort(),
    );
  });
});

describe("graphRun", () => {
  const attempt: StepAttempt = {
    request_entry: 7,
    outputs: [{ name: "result", kind: "annotations", entry: 9, count: 3 }],
  };
  const detail: ThreadDetail = {
    steps: [
      { step_key: "prepare_subject.expand", progress: "done", display_state: "done" },
      { step_key: "annotate", progress: "in_progress", display_state: "input", attempt },
      { step_key: "review_annotations", progress: "not_due", display_state: "upcoming" },
    ],
    // C's group state, which the graph shows as it is, even where its own steps read otherwise.
    groups: [{ group_key: "prepare_subject", display_state: "failed", settled_steps: 1, steps: 1 }],
  };

  it("puts module C's states and a step's attempt on the nodes, the group's on a collapsed sub-workflow (W-22 P7)", () => {
    const run = graphRun(workflowGraph(annotateAndModel, fixtureCatalogue(), new Set()), detail);
    expect(run.get("prepare_subject")).toEqual({ state: "failed", attempt: null, group: { settled: 1, steps: 1 } });
    expect(run.get("annotate")).toEqual({ state: "input", attempt, group: null });
    expect(run.has(ARTIFACT_NODE)).toBe(false);
    // gives an opened sub-workflow's steps their own states.
    {
      const run = graphRun(workflowGraph(annotateAndModel, fixtureCatalogue(), new Set(["prepare_subject"])), detail);
      const inner = [...run.entries()].find(([id]) => id !== "prepare_subject" && id.startsWith("prepare_subject"));
      expect(inner?.[1].state).toBe("done");
    }
  });
});

describe("selector-read ports", () => {
  // F40: a read's type is the value kind its selector version renders, as the step catalogue says.
  it("types a read by the step catalogue, text where it renders only text, and leaves an unknown version untyped", () => {
    const portKinds = (catalogue: ReturnType<typeof fixtureCatalogue>, name: string) =>
      workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set())
        .nodes.find((node) => node.id === "annotate")
        ?.ports.find((port) => port.name === name)?.kinds;
    expect(portKinds(fixtureCatalogue(), "corpus")).toEqual(["item"]);
    expect(portKinds(fixtureCatalogue(), "labels")).toEqual(["text"]);
    expect(portKinds(fixtureCatalogue({ selectorValueKinds: new Map() }), "labels")).toEqual([]);
  });
});

describe("abstract steps (ADR-0043)", () => {
  const ACCEPTS = ["https://w3id.org/hisqu/dmw/process#StepDefinition"];
  const abstractStep = (
    key: string,
    label: string,
    required: boolean,
    inputBindings: Readonly<Record<string, { fromStep: string; part: string }>> = {},
  ) =>
    ({
      kind: "abstract",
      key,
      role: "main",
      start: "automatic",
      accepts: ACCEPTS,
      required,
      label,
      description: `${label}, as bound.`,
      inputBindings,
    }) as const;
  /** A fictional skeleton: an optional `examples`, a required `produce` that reads it, and a required `review` of the result. */
  const skeleton: WorkflowDefinition = {
    reference: "0192f0e2-aaaa-7000-8000-0000000000e1@c0ffe01",
    name: "Develop a result",
    description: "",
    exports: { result: { fromStep: "review", part: "result" } },
    steps: [
      abstractStep("examples", "Find examples", false),
      abstractStep("produce", "Produce the result", true, { examples: { fromStep: "examples", part: "result" } }),
      abstractStep("review", "Review the result", true, { annotations: { fromStep: "produce", part: "result" } }),
    ],
  };
  /** Binds `produce` and `review`, and leaves the optional `examples` unbound. */
  const nesting: WorkflowDefinition = {
    reference: "0192f0e2-aaaa-7000-8000-0000000000e2@c0ffe02",
    name: "Fictional annotation",
    description: "",
    exports: {},
    steps: [
      {
        kind: "workflow",
        key: "develop",
        role: "main",
        workflow: skeleton.reference,
        inputBindings: {},
        definitions: {
          produce: { definition: "step-annotate@1", inputBindings: {} },
          review: { definition: "step-review@1", inputBindings: {} },
        },
      },
    ],
  };
  const catalogue = fixtureCatalogue();
  const withBoth = {
    ...catalogue,
    workflows: new Map([...catalogue.workflows, [skeleton.reference, skeleton], [nesting.reference, nesting]]),
  };

  // Spec: P-14 as ADR-0043 amends it, an abstract step is a placement drawn with its label and no definition.
  it("draws the skeleton's abstract steps by their labels, wired as the skeleton wires them", () => {
    const graph = workflowGraph(skeleton, withBoth, new Set());
    const abstractSteps = graph.nodes.flatMap((node) => (node.kind === "abstract_step" ? [[node.id, node.label]] : []));
    expect(abstractSteps).toEqual([
      ["examples", "Find examples"],
      ["produce", "Produce the result"],
      ["review", "Review the result"],
    ]);
    expect(edges(graph, "step_result")).toEqual([
      "examples.out:result -> produce.in:examples (flow)",
      "produce.out:result -> review.in:annotations (flow)",
    ]);
  });

  // Spec: ADR-0043 D5, a use's bound definitions run in the abstract steps' places, and an unbound optional one is absent.
  it("resolves what a use binds in the abstract steps' places, and leaves an unbound optional one out", () => {
    const graph = workflowGraph(nesting, withBoth, new Set(["develop"]));
    const inner = graph.nodes.filter((node) => node.parentId === "develop" && !isSourceNode(node));
    expect(inner.map((node) => [node.id, node.kind, node.kind === "step" ? node.reference : null])).toEqual([
      ["develop.produce", "step", "step-annotate@1"],
      ["develop.review", "step", "step-review@1"],
    ]);
    expect(edges(graph, "step_result")).toContain("develop.produce.out:result -> develop.review.in:annotations (flow)");
    const collapsed = workflowGraph(nesting, withBoth, new Set()).nodes.find((node) => node.id === "develop");
    expect(collapsed?.kind === "sub_workflow" ? collapsed.stepNames : null).toEqual([
      catalogue.steps.get("step-annotate@1")?.name,
      catalogue.steps.get("step-review@1")?.name,
    ]);
    expect([...stepNumbers(nesting, withBoth).keys()]).toEqual(["develop.produce", "develop.review"]);
  });

  // Spec: ADR-0043 D5 step 1 (Sol r2 R2-2), a binding's wire names a step of the Workflow that holds the use, so it is drawn there, into the use.
  it("draws a binding's wire from the step of the Workflow that holds the use", () => {
    const parentWired: WorkflowDefinition = {
      ...nesting,
      steps: [
        { kind: "step", key: "ask", role: "main", step: "step-annotate@1", start: "automatic", inputBindings: {} },
        {
          kind: "workflow",
          key: "develop",
          role: "main",
          workflow: skeleton.reference,
          inputBindings: {},
          definitions: {
            produce: { definition: "step-annotate@1", inputBindings: { intent: { fromStep: "ask", part: "result" } } },
            review: { definition: "step-review@1", inputBindings: {} },
          },
        },
      ],
    };
    const graph = workflowGraph(
      parentWired,
      { ...withBoth, workflows: new Map([...withBoth.workflows, [parentWired.reference, parentWired]]) },
      new Set(["develop"]),
    );
    expect(edges(graph, "step_result")).toContain("ask.out:result -> develop.in:produce.intent (flow)");
    expect(edges(graph, "step_result").filter((edge) => edge.includes("develop.produce.in:intent"))).toEqual([]);
  });
});
