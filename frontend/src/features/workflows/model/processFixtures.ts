import type {
  ArtifactSummary,
  ItemTarget,
  NamedItem,
  ProcessCatalogue,
  SelectorRead,
  StepSummary,
  StepUse,
  SubWorkflowUse,
  WorkflowDefinition,
} from "../../../api/content/processDefinitions";

/**
 * Fictional process items for tests: the seed's `annotate_and_model` as the acceptance
 * script describes it (processes-build-plan.md): five main steps, the input sub-workflow
 * `prepare_subject`, the guideline artifact made by `build_annotation_guideline`, the
 * corpus description read by role and made by hand, the label list and the competency
 * questions.
 */

export const ANNOTATE_AND_MODEL = "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1";
export const PREPARE_SUBJECT = "0192f0e2-aaaa-7000-8000-000000000002@c0ffee2";
export const BUILD_GUIDELINE = "0192f0e2-aaaa-7000-8000-000000000003@c0ffee3";
export const GUIDELINE_ITEM = "0192f0e2-bbbb-7000-8000-000000000009";
export const CORPUS_ITEM = "0192f0e2-bbbb-7000-8000-000000000010";
export const LABEL_LIST_ITEM = "0192f0e2-bbbb-7000-8000-000000000011";
export const CORPUS_ROLE: ItemTarget = { by: "role", role: "corpus_description" };
export const LABEL_LIST_ROLE: ItemTarget = { by: "role", role: "label_list" };

function read(input: string, selector: string, ...targets: ItemTarget[]): SelectorRead {
  return { input, selector, targets };
}

function step(reference: string, name: string, kind: StepSummary["kind"], extra: Partial<StepSummary> = {}): StepSummary {
  return { reference, name, description: `${name}.`, kind, tool: null, selectorReads: [], proposes: null, ...extra };
}

function stepUse(key: string, role: StepUse["role"], step: string, extra: Partial<StepUse> = {}): StepUse {
  return { kind: "step", key, role, step, start: "automatic", inputBindings: {}, ...extra };
}

function subWorkflowUse(key: string, role: SubWorkflowUse["role"], workflow: string): SubWorkflowUse {
  return { kind: "workflow", key, role, workflow };
}

export const STEPS: readonly StepSummary[] = [
  step("step-expand@1", "Expand abbreviations", "tool", {
    tool: "tool-expand-abbreviations@1",
    selectorReads: [read("table", "item", { by: "version", version: "abbreviation-table@1" }), read("units", "subject_text")],
  }),
  step("step-annotate@1", "Annotate", "agent", {
    selectorReads: [
      read("guideline", "item", { by: "item", item: GUIDELINE_ITEM }),
      read("corpus", "item", CORPUS_ROLE),
      read("labels", "label_list", LABEL_LIST_ROLE),
      read("document", "subject_text"),
    ],
  }),
  step("step-review@1", "Review annotations", "human"),
  step("step-propose@1", "Propose model change", "agent", { selectorReads: [read("corpus", "item", CORPUS_ROLE), read("questions", "competency_questions")] }),
  step("step-check@1", "Run checks", "tool", { tool: "builtin:run_checks@1" }),
  step("step-assess@1", "Assess the result", "agent"),
  step("step-render@1", "Render the guideline", "tool", {
    tool: "tool-render-guideline@2",
    selectorReads: [read("label_list", "label_list", LABEL_LIST_ROLE)],
    proposes: { by: "item", item: GUIDELINE_ITEM },
  }),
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
        inputBindings: { annotations: { fromStep: "annotate", part: "result" }, decision: { fromStep: "review_annotations", part: "result" } },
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
export const CORPUS_DESCRIPTION: ArtifactSummary = { reference: `${CORPUS_ITEM}@d00d002`, name: "Corpus description", madeBy: null };

export const LABEL_LIST: NamedItem = { reference: `${LABEL_LIST_ITEM}@d00d003`, name: "Core labels", kind: "label_list" };

export function fixtureCatalogue(overrides: Partial<ProcessCatalogue> = {}): ProcessCatalogue {
  return {
    workflows: new Map(WORKFLOWS.map((workflow) => [workflow.reference, workflow])),
    steps: new Map(STEPS.map((summary) => [summary.reference, summary])),
    artifacts: new Map([
      [GUIDELINE_ITEM, GUIDELINE],
      ["role:corpus_description", CORPUS_DESCRIPTION],
    ]),
    namedItems: new Map([["role:label_list", LABEL_LIST]]),
    declaredProducers: new Map(),
    ...overrides,
  };
}

export function fixtureWorkflow(reference: string): WorkflowDefinition {
  const workflow = WORKFLOWS.find((candidate) => candidate.reference === reference);
  if (workflow === undefined) {
    throw new Error(`no fixture Workflow ${reference}`);
  }
  return workflow;
}
