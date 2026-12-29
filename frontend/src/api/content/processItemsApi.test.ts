import { describe, expect, it } from "vitest";
import { decodeProcessItem } from "./processItemsApi";
import { newStepDefinition } from "../../features/processAuthoring/steps/stepDefinitions";

// Fictional item versions in the shapes of `GET /content/items/{ref}`.
const STEP_REFERENCE = "0192f0e2-aaaa-7000-8000-00000000000a@b10b0001";

function itemBody(kind: string, definition: unknown, extra: Record<string, unknown> = {}) {
  return {
    reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1",
    kind,
    name: "Fictional",
    rdf: null,
    competency_question: null,
    definition,
    ...extra,
  };
}

describe("decodeProcessItem", () => {
  // Spec: T-1b/P-21: display instructions are translated; the editor keeps source words.
  it("reads person-step display instructions separately from the source", () => {
    const definition = newStepDefinition("human", "Fictional step", "");
    const item = decodeProcessItem(
      itemBody("step", { kind: "step", definition }, { instructions: "Prüfen Sie den Text." }),
    );
    expect(item.kind === "step" ? [item.step.instructions, item.step.definition] : null).toEqual([
      "Prüfen Sie den Text.",
      definition,
    ]);
  });
  // Spec: F102 CP-04: a step's ports are module B's, served with its version, every response's
  // parts included (a curator's review of a change set gives its decision and the change set).
  it("reads the ports module B serves with a step version, and none where it serves none", () => {
    const definition = newStepDefinition("human", "Fictional step", "");
    const ports = {
      inputs: { change: { accepts: ["change_set"], required: true } },
      outputs: { comment: ["text"], choice: ["choice"], result: ["change_set"] },
    };
    const read = (extra: Record<string, unknown>) =>
      decodeProcessItem(itemBody("step", { kind: "step", definition }, extra));
    const items = [read({ ports }), read({ ports: { inputs: {}, outputs: null } }), read({})];
    expect(items.map((item) => (item.kind === "step" ? item.step.ports : undefined))).toEqual([
      ports,
      { inputs: {}, outputs: null },
      null,
    ]);
  });
  // Spec: RL-2: Thread step labels use the server's display words; editing keeps source text. P-21 (Sol German names
  // S-detail): a Workflow's view shows the name and description the server gives in the person's language.
  const workflowDefinition = {
    kind: "workflow",
    name: "Fictional ingest",
    description: "Ingests fictional texts.",
    structure: { kind: "sequence" },
    steps: [],
    exports: {},
    derived_from: null,
  };
  it.each([
    ...(["agent", "human", "tool", "talk"] as const).map((kind) => {
      const definition = newStepDefinition(kind, "Fictional step", "Works on fictional text.");
      return [
        `${kind} step`,
        itemBody(
          "step",
          { kind: "step", definition },
          { name: "Fiktiver Schritt", description: "Bearbeitet fiktiven Text." },
        ),
        ["Fiktiver Schritt", "Bearbeitet fiktiven Text.", definition],
      ] as const;
    }),
    [
      "Workflow",
      itemBody("workflow", workflowDefinition, { name: "Fiktiv einlesen", description: "Liest fiktive Texte ein." }),
      ["Fiktiv einlesen", "Liest fiktive Texte ein."],
    ] as const,
  ])("shows the localized %s without rewriting its definition", (_kind, body, shown) => {
    const item = decodeProcessItem(body);
    const words =
      item.kind === "step"
        ? [item.step.name, item.step.description, item.step.definition]
        : item.kind === "workflow"
          ? [item.workflow.name, item.workflow.description]
          : null;
    expect(words).toEqual(shown);
  });

  it("reads a dmw-workflow/1 as a pipeline of main steps", () => {
    const item = decodeProcessItem(
      itemBody(
        "workflow",
        {
          kind: "workflow",
          name: "Old",
          description: "",
          structure: { kind: "sequence" },
          steps: [{ key: "annotate", step: STEP_REFERENCE, start: "automatic", input_bindings: {} }],
          derived_from: null,
        },
        { name: "Old" },
      ),
    );
    expect(item).toEqual({
      kind: "workflow",
      workflow: {
        reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1",
        name: "Old",
        description: "",
        exports: {},
        steps: [
          { kind: "step", key: "annotate", role: "main", step: STEP_REFERENCE, start: "automatic", inputBindings: {} },
        ],
      },
    });
  });

  it("reads a dmw-workflow/2 with roles, a sub-workflow and exports", () => {
    const item = decodeProcessItem(
      itemBody("workflow", {
        kind: "workflow",
        name: "New",
        description: "",
        structure: { kind: "sequence" },
        steps: [
          { key: "prepare", workflow: "0192f0e2-aaaa-7000-8000-000000000002@c0ffee2", role: "input" },
          {
            key: "annotate",
            step: STEP_REFERENCE,
            role: "main",
            start: "on_request",
            input_bindings: { text: { from_step: "prepare", part: "expanded" } },
          },
        ],
        exports: { result: { from_step: "annotate", part: "result" } },
        derived_from: null,
      }),
    );
    expect(item.kind === "workflow" ? item.workflow.steps : null).toEqual([
      {
        kind: "workflow",
        key: "prepare",
        role: "input",
        workflow: "0192f0e2-aaaa-7000-8000-000000000002@c0ffee2",
        inputBindings: {},
        definitions: {},
      },
      {
        kind: "step",
        key: "annotate",
        role: "main",
        step: STEP_REFERENCE,
        start: "on_request",
        inputBindings: { text: { fromStep: "prepare", part: "expanded" } },
      },
    ]);
    expect(item.kind === "workflow" ? item.workflow.exports : null).toEqual({
      result: { fromStep: "annotate", part: "result" },
    });
  });

  // Spec: Johannes, 4 Nov 15:15: the graph shows which step inputs the Workflow's start form fills
  // (`declared_inputs[].destination`, `<step key>.<input>`), so it reads them with the Workflow.
  it("reads the step inputs a Workflow's start form fills", () => {
    const declared = [
      {
        name: "intent",
        label: "Research intent",
        description: "",
        destination: "annotate.intent",
        required: false,
        accepts: [],
      },
      { name: "entry", label: "Entry", description: "", destination: "annotate.entry", required: true, accepts: [] },
    ];
    const definition = {
      kind: "workflow",
      name: "Fictional",
      description: "",
      structure: { kind: "sequence" },
      steps: [],
      exports: {},
      derived_from: null,
      declared_inputs: declared,
    };
    const item = decodeProcessItem(itemBody("workflow", definition));
    expect(item.kind === "workflow" ? item.workflow.startInputs : null).toEqual(["annotate.intent", "annotate.entry"]);
  });

  it("reads a tool step's tool and the items its selectors name", () => {
    const item = decodeProcessItem(
      itemBody("step", {
        kind: "step",
        definition: {
          kind: "tool",
          name: "Expand abbreviations",
          description: "",
          tool: "builtin:run_checks@1",
          inputs: {
            table: {
              source: "selector",
              selector: { kind: "item", version: 1, item: { item: "0192f0e2-bbbb-7000-8000-000000000001" } },
            },
            corpus: {
              source: "selector",
              selector: { kind: "item", version: 1, item: { role: "corpus_description" } },
            },
            terms: {
              source: "selector",
              selector: {
                kind: "ontology_terms",
                version: 3,
                term_kinds: ["class"],
                modules: [{ version: "0192f0e2-bbbb-7000-8000-000000000002@c0ffee" }],
                filter: "all",
                render: "term_cards",
                annotation_properties: [],
                annotation_properties_from: { role: "term_properties" },
              },
            },
            questions: {
              source: "selector",
              selector: { kind: "competency_questions", version: 1, tags: [], include_sparql: false },
            },
            text: { source: "input", input: "subject" },
          },
          input_slots: {},
          parameters: {},
          propose: {
            output: "result",
            title: "A table",
            as: { kind: "artifact", name: "Table", item: { role: "abbreviation_table" } },
          },
          requirements: [],
          limits: null,
        },
      }),
    );
    expect(item).toMatchObject({
      kind: "step",
      step: {
        kind: "tool",
        tool: "builtin:run_checks@1",
        selectorReads: [
          {
            input: "table",
            selector: { kind: "item" },
            targets: [{ by: "item", item: "0192f0e2-bbbb-7000-8000-000000000001" }],
          },
          { input: "corpus", selector: { kind: "item" }, targets: [{ by: "role", role: "corpus_description" }] },
          {
            input: "terms",
            selector: { kind: "ontology_terms" },
            targets: [
              { by: "version", version: "0192f0e2-bbbb-7000-8000-000000000002@c0ffee" },
              { by: "role", role: "term_properties" },
            ],
          },
          { input: "questions", selector: { kind: "competency_questions" }, targets: [] },
        ],
        proposes: { by: "role", role: "abbreviation_table" },
      },
    });
  });

  // Spec: processes.md P-13: an artifact's version names the Run that made it and the Workflow that Run followed.
  // A Run can be known without its Workflow; there is no maker only where neither is known.
  it.each([
    ["a Run of a Workflow", "guideline@c0ffee3", "run-1", { workflow: "guideline@c0ffee3", thread: "run-1" }],
    ["a Run without a Workflow", null, "run-1", { workflow: null, thread: "run-1" }],
    ["neither", null, null, null],
  ])("reads what made an artifact: %s", (_maker, workflow, thread, madeBy) => {
    const served = { change_set_id: "change-1", thread, workflow, origin_entries: [] };
    expect(decodeProcessItem(itemBody("artifact", null, { made_by: served }))).toMatchObject({
      kind: "artifact",
      artifact: { madeBy },
    });
  });

  it("reads no maker where an artifact was not merged from a change set", () => {
    expect(decodeProcessItem(itemBody("artifact", null, { made_by: null }))).toMatchObject({
      artifact: { madeBy: null },
    });
  });

  it("names every other kind by its reference, name and kind", () => {
    expect(decodeProcessItem(itemBody("label_list", { kind: "label_list" }))).toMatchObject({
      kind: "other",
      item: { reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1", kind: "label_list" },
    });
  });

  it("reads a tool item's outputs and model use, and a label list's labels", () => {
    const tool = decodeProcessItem(
      itemBody("tool", {
        kind: "tool",
        name: "render_guideline",
        description: "",
        runtime: "node",
        model_use: "none",
        inputs: {},
        parameters: {},
        outputs: { guideline: { kind: "text", description: null } },
      }),
    );
    expect(tool).toEqual({
      kind: "tool",
      tool: {
        reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1",
        name: "render_guideline",
        outputs: { guideline: "text" },
        modelUse: "none",
      },
    });
    const labels = decodeProcessItem(
      itemBody("label_list", {
        kind: "label_list",
        name: "Labels",
        description: "",
        labels: [{ key: "a" }, { key: "b" }],
      }),
    );
    expect(labels).toMatchObject({ kind: "other", item: { kind: "label_list", labelCount: 2 } });
  });

  it("reads steps that propose into the corpus, write instance data or ask for a file", () => {
    const corpus = decodeProcessItem(
      itemBody("step", {
        kind: "step",
        definition: {
          kind: "tool",
          name: "Import the document records",
          description: "",
          tool: "0192f0e2-aaaa-7000-8000-00000000000b@b10b0002",
          inputs: { path: { source: "input", input: "path" } },
          input_slots: { path: { accepts: ["text"], required: true } },
          parameters: {},
          propose: {
            output: "corpus",
            title: "Replace the corpus",
            as: { kind: "corpus", corpus: "bound", mode: "replace_all" },
          },
          requirements: [],
          limits: null,
        },
      }),
    );
    expect(corpus).toMatchObject({
      kind: "step",
      step: { proposes: null, definition: { propose: { as: { kind: "corpus", mode: "replace_all" } } } },
    });
    const extraction = decodeProcessItem(
      itemBody("step", {
        kind: "step",
        definition: {
          kind: "agent",
          name: "Extract",
          description: "",
          prompt: "0192f0e2-aaaa-7000-8000-00000000000c@b10b0003",
          placeholders: {},
          inputs: {},
          skills: [],
          tools: { dmw: [], item_tools: [], skill_servers: [] },
          output: { kind: "instance_data", required: true },
          session: { mode: "isolated" },
          context_compaction: { method: "none", version: 1, parameters: {} },
          requirements: [],
          limits: null,
        },
      }),
    );
    expect(extraction).toMatchObject({ kind: "step", step: { definition: { output: { kind: "instance_data" } } } });
    const file = decodeProcessItem(
      itemBody("step", {
        kind: "step",
        definition: {
          kind: "human",
          name: "Choose the file",
          description: "",
          instructions: "",
          inputs: {},
          response: { kind: "workspace_file", suffixes: [".json"] },
        },
      }),
    );
    expect(file).toMatchObject({
      kind: "step",
      step: { definition: { response: { kind: "workspace_file", suffixes: [".json"] } } },
    });
  });
});
