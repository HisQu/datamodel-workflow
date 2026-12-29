import type { PlaceholderSource, Selector, ValueKind } from "../../../api/content/authoring/selectorDecoders";
import type {
  AgentStepDefinition,
  HumanStepDefinition,
  ToolStepDefinition,
} from "../../../api/content/authoring/stepDecoders";
import type {
  ArtifactSummary,
  NamedItem,
  ProcessCatalogue,
  StepPorts,
  StepSummary,
  StepUse,
  SubWorkflowUse,
  ToolSummary,
  WorkflowDefinition,
} from "../../../api/content/processDefinitions";
import { stepSummaryOf } from "../../../api/content/processItemsApi";
import { holdProcessTerms } from "../../../api/content/processTermWords";

/**
 * Fictional process items for tests: the seed's `annotate_and_model` as the acceptance
 * script describes it (processes-build-plan.md): five main steps, the input sub-workflow
 * `prepare_subject`, the guideline artifact made by `build_annotation_guideline`, the
 * corpus description read by role and made by hand, the label list and the competency
 * questions. Steps carry whole definitions, as the server sends them.
 */

export const ANNOTATE_AND_MODEL = "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1";
export const PREPARE_SUBJECT = "0192f0e2-aaaa-7000-8000-000000000002@c0ffee2";
export const BUILD_GUIDELINE = "0192f0e2-aaaa-7000-8000-000000000003@c0ffee3";
export const GUIDELINE_ITEM = "0192f0e2-bbbb-7000-8000-000000000009";
export const CORPUS_ITEM = "0192f0e2-bbbb-7000-8000-000000000010";
export const LABEL_LIST_ITEM = "0192f0e2-bbbb-7000-8000-000000000011";
export const EXPAND_TOOL = "tool-expand-abbreviations@1";
export const RUN_CHECKS = "builtin:run_checks@1";

const selected = (selector: Selector): PlaceholderSource => ({ source: "selector", selector });
const bound = (input: string): PlaceholderSource => ({ source: "input", input });
const subject = selected({ kind: "subject_text", version: 1, scope: "document", render: "numbered_segments" });
const labels = selected({
  kind: "label_list",
  version: 1,
  label_list: { role: "label_list" },
  include_guidelines: true,
  include_examples: "matching_subject",
});
const corpus = selected({ kind: "item", version: 1, item: { role: "corpus_description" } });

function agent(name: string, extra: Partial<AgentStepDefinition>): AgentStepDefinition {
  return {
    kind: "agent",
    name,
    description: `${name}.`,
    prompt: "prompt@1",
    placeholders: {},
    inputs: {},
    skills: [],
    tools: { dmw: [], item_tools: [], skill_servers: [] },
    output: { kind: "text" },
    session: { mode: "isolated" },
    context_compaction: { method: "none", version: 1, parameters: {} },
    requirements: [],
    limits: null,
    ...extra,
  };
}

function tool(name: string, reference: string, extra: Partial<ToolStepDefinition>): ToolStepDefinition {
  return {
    kind: "tool",
    name,
    description: `${name}.`,
    tool: reference,
    inputs: {},
    input_slots: {},
    parameters: {},
    propose: null,
    requirements: [],
    limits: null,
    ...extra,
  };
}

function human(name: string, extra: Partial<HumanStepDefinition>): HumanStepDefinition {
  return {
    kind: "human",
    name,
    description: `${name}.`,
    instructions: "Check them.",
    inputs: {},
    response: { kind: "text" },
    ...extra,
  };
}

/** A step's ports as module B serves them with its version, written out: its slots, and the parts its output, response or tool gives. */
const served = (
  outputs: Readonly<Record<string, readonly ValueKind[]>>,
  inputs: StepPorts["inputs"] = {},
): StepPorts => ({ inputs, outputs });

/** A plain agent step that writes text: for tests that need any step. */
export function agentStepSummary(reference: string): StepSummary {
  return stepSummaryOf(reference, agent(reference, {}), served({ answer: ["text"] }));
}

function stepUse(key: string, role: StepUse["role"], step: string, extra: Partial<StepUse> = {}): StepUse {
  return { kind: "step", key, role, step, start: "automatic", inputBindings: {}, ...extra };
}

function subWorkflowUse(key: string, role: SubWorkflowUse["role"], workflow: string): SubWorkflowUse {
  return { kind: "workflow", key, role, workflow, inputBindings: {}, definitions: {} };
}

export const STEPS: readonly StepSummary[] = [
  stepSummaryOf(
    "step-expand@1",
    tool("Expand abbreviations", EXPAND_TOOL, {
      inputs: {
        table: selected({ kind: "item", version: 1, item: { version: "abbreviation-table@1" } }),
        units: subject,
      },
    }),
    served({ expanded: ["text_units"] }),
  ),
  stepSummaryOf(
    "step-annotate@1",
    agent("Annotate", {
      placeholders: {
        guideline: selected({ kind: "item", version: 1, item: { item: GUIDELINE_ITEM } }),
        corpus,
        labels,
        document: subject,
        expanded: bound("expanded"),
      },
      inputs: { expanded: { accepts: ["text_units"], required: false } },
      output: {
        kind: "annotations",
        label_list_placeholder: "labels",
        required: true,
        destination: "content_change_set",
      },
    }),
    served({ answer: ["text"], result: ["annotations"] }, { expanded: { accepts: ["text_units"], required: false } }),
  ),
  stepSummaryOf(
    "step-review@1",
    human("Review annotations", {
      inputs: { annotations: { accepts: ["annotations"], required: true } },
      response: { kind: "review_output", input: "annotations", comment: "optional" },
    }),
    served(
      { comment: ["text"], result: ["annotations"] },
      { annotations: { accepts: ["annotations"], required: true } },
    ),
  ),
  stepSummaryOf(
    "step-propose@1",
    agent("Propose model change", {
      placeholders: {
        corpus,
        questions: selected({ kind: "competency_questions", version: 1, tags: [], include_sparql: false }),
        annotations: bound("annotations"),
        decision: bound("decision"),
      },
      inputs: {
        annotations: { accepts: ["annotations"], required: true },
        decision: { accepts: ["annotations"], required: false },
      },
      output: { kind: "change_set", allowed_item_kinds: ["ontology_module"], required: true },
    }),
    served(
      { answer: ["text"], result: ["change_set"] },
      {
        annotations: { accepts: ["annotations"], required: true },
        decision: { accepts: ["annotations"], required: false },
      },
    ),
  ),
  stepSummaryOf(
    "step-check@1",
    tool("Run checks", RUN_CHECKS, {
      inputs: { change_set: bound("change_set") },
      input_slots: { change_set: { accepts: ["change_set"], required: true } },
    }),
    served({ report: ["check_report"] }, { change_set: { accepts: ["change_set"], required: true } }),
  ),
  stepSummaryOf("step-assess@1", agent("Assess the result", {}), served({ answer: ["text"] })),
  stepSummaryOf(
    "step-render@1",
    tool("Render the guideline", "tool-render-guideline@2", {
      inputs: {
        label_list: labels,
        terms: selected({
          kind: "ontology_terms",
          version: 3,
          term_kinds: ["class"],
          modules: [],
          filter: "all",
          render: "term_cards",
          annotation_properties: ["http://example.invalid/petitions#triggerPhrase"],
        }),
      },
      propose: {
        output: "guideline",
        title: "Guideline",
        as: { kind: "artifact", name: "Annotation guideline", item: { item: GUIDELINE_ITEM } },
      },
    }),
    served({ result: ["change_set"] }),
  ),
];

export const TOOLS: readonly ToolSummary[] = [
  { reference: EXPAND_TOOL, name: "expand_abbreviations", outputs: { expanded: "text_units" }, modelUse: "none" },
  { reference: RUN_CHECKS, name: "run_checks", outputs: { report: "check_report" }, modelUse: "none" },
];

export const WORKFLOWS: readonly WorkflowDefinition[] = [
  {
    reference: ANNOTATE_AND_MODEL,
    name: "Annotate and model",
    description: "Annotate a document and propose the model change it needs.",
    exports: {},
    steps: [
      subWorkflowUse("prepare_subject", "input", PREPARE_SUBJECT),
      stepUse("annotate", "main", "step-annotate@1", {
        inputBindings: { expanded: { fromStep: "prepare_subject", part: "expanded" } },
      }),
      stepUse("review_annotations", "main", "step-review@1", {
        inputBindings: { annotations: { fromStep: "annotate", part: "result" } },
      }),
      stepUse("propose", "main", "step-propose@1", {
        inputBindings: {
          annotations: { fromStep: "annotate", part: "result" },
          decision: { fromStep: "review_annotations", part: "result" },
        },
      }),
      stepUse("check", "main", "step-check@1", {
        inputBindings: { change_set: { fromStep: "propose", part: "result" } },
      }),
      stepUse("assess", "main", "step-assess@1", { start: "on_request" }),
    ],
  },
  {
    reference: PREPARE_SUBJECT,
    name: "Prepare the subject",
    description: "Expand the abbreviations of the subject document.",
    exports: { expanded: { fromStep: "expand", part: "expanded" } },
    steps: [stepUse("expand", "main", "step-expand@1")],
  },
  {
    reference: BUILD_GUIDELINE,
    name: "Build the annotation guideline",
    description: "Render the annotation guideline from the label list.",
    exports: {},
    steps: [stepUse("render", "main", "step-render@1")],
  },
];

export const GUIDELINE: ArtifactSummary = {
  reference: `${GUIDELINE_ITEM}@d00d001`,
  name: "Annotation guideline",
  madeBy: { workflow: BUILD_GUIDELINE, thread: "0192f0e2-cccc-7000-8000-000000000001" },
};

/** Made by hand, read by role. */
export const CORPUS_DESCRIPTION: ArtifactSummary = {
  reference: `${CORPUS_ITEM}@d00d002`,
  name: "Corpus description",
  madeBy: null,
};

export const LABEL_LIST: NamedItem = {
  reference: `${LABEL_LIST_ITEM}@d00d003`,
  name: "Core labels",
  kind: "label_list",
  labelCount: 14,
};

export function fixtureCatalogue(overrides: Partial<ProcessCatalogue> = {}): ProcessCatalogue {
  return {
    workflows: new Map(WORKFLOWS.map((workflow) => [workflow.reference, workflow])),
    steps: new Map(STEPS.map((summary) => [summary.reference, summary])),
    tools: new Map(TOOLS.map((summary) => [summary.reference, summary])),
    dmwToolTitles: new Map(),
    artifacts: new Map([
      [GUIDELINE_ITEM, GUIDELINE],
      ["role:corpus_description", CORPUS_DESCRIPTION],
    ]),
    namedItems: new Map([["role:label_list", LABEL_LIST]]),
    itemCounts: new Map([["competency_question", 4]]),
    declaredProducers: new Map(),
    selectorValueKinds: new Map([
      ["label_list@1", null],
      ["item@1", "item"],
    ]),
    versions: new Map([
      [GUIDELINE.reference, "1.2.0"],
      [CORPUS_DESCRIPTION.reference, "1.0.0"],
      [LABEL_LIST.reference, "2.1.0"],
    ]),
    bindings: null,
    ...overrides,
  };
}

export const DENSE = "0192f0e2-aaaa-7000-8000-0000000000d3@c0ffeed";

/**
 * A fictional dense Workflow (review round 2, R1 and R2): Annotate, then `count - 1`
 * Propose steps that each bind both their inputs to Annotate's result, so every Propose
 * after the first is reached by two edges that skip steps.
 */
export function denseWorkflow(count: number): WorkflowDefinition {
  const proposes = Array.from({ length: count - 1 }, (_, index) =>
    stepUse(`s${String(index + 1)}`, "main", "step-propose@1", {
      inputBindings: { annotations: { fromStep: "s0", part: "result" }, decision: { fromStep: "s0", part: "result" } },
    }),
  );
  return {
    reference: DENSE,
    name: "Dense",
    description: "",
    exports: {},
    steps: [stepUse("s0", "main", "step-annotate@1"), ...proposes],
  };
}

export function fixtureWorkflow(reference: string): WorkflowDefinition {
  const workflow = WORKFLOWS.find((candidate) => candidate.reference === reference);
  if (workflow === undefined) {
    throw new Error(`no fixture Workflow ${reference}`);
  }
  return workflow;
}

/** Holds what each step kind implies on the two step axes, as the server serves it (`process-terms`, module B's `KIND_AXES`). */
export function holdServedKindAxes(): void {
  holdProcessTerms({
    core: "dmw-process 1.2.0-dev",
    terms: [],
    itemKinds: {},
    stepKinds: {},
    stepKindAxes: {
      agent: { needsPerson: null, usesLlm: true },
      human: { needsPerson: true, usesLlm: false },
      tool: { needsPerson: null, usesLlm: false },
      talk: { needsPerson: true, usesLlm: true },
    },
  });
}
