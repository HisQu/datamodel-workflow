import { describe, expect, it } from "vitest";
import { decodeProcessItem } from "./processItemsApi";

// Fictional item versions in the shapes of `GET /content/items/{ref}`.
const STEP_REFERENCE = "0192f0e2-aaaa-7000-8000-00000000000a@b10b0001";

function itemBody(kind: string, definition: unknown, extra: Record<string, unknown> = {}) {
  return { reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1", kind, name: "Fictional", rdf: null, competency_question: null, definition, ...extra };
}

describe("decodeProcessItem", () => {
  it("reads a dmw-workflow/1 as a pipeline of main steps", () => {
    const item = decodeProcessItem(
      itemBody("workflow", {
        kind: "workflow",
        name: "Old",
        description: "",
        structure: { kind: "sequence" },
        steps: [{ key: "annotate", step: STEP_REFERENCE, start: "automatic", input_bindings: {} }],
        derived_from: null,
      }),
    );
    expect(item).toEqual({
      kind: "workflow",
      workflow: {
        reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1",
        name: "Old",
        description: "",
        exports: {},
        steps: [{ kind: "step", key: "annotate", role: "main", step: STEP_REFERENCE, start: "automatic", inputBindings: {} }],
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
          { key: "annotate", step: STEP_REFERENCE, role: "main", start: "on_request", input_bindings: { text: { from_step: "prepare", part: "expanded" } } },
        ],
        exports: { result: { from_step: "annotate", part: "result" } },
        derived_from: null,
      }),
    );
    expect(item.kind === "workflow" ? item.workflow.steps : null).toEqual([
      { kind: "workflow", key: "prepare", role: "input", workflow: "0192f0e2-aaaa-7000-8000-000000000002@c0ffee2" },
      { kind: "step", key: "annotate", role: "main", step: STEP_REFERENCE, start: "on_request", inputBindings: { text: { fromStep: "prepare", part: "expanded" } } },
    ]);
    expect(item.kind === "workflow" ? item.workflow.exports : null).toEqual({ result: { fromStep: "annotate", part: "result" } });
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
            table: { source: "selector", selector: { kind: "item", version: 1, item: { item: "0192f0e2-bbbb-7000-8000-000000000001" } } },
            corpus: { source: "selector", selector: { kind: "item", version: 1, item: { role: "corpus_description" } } },
            terms: { source: "selector", selector: { kind: "ontology_terms", version: 3, modules: [{ version: "0192f0e2-bbbb-7000-8000-000000000002@c0ffee" }], annotation_properties_from: { role: "term_properties" } } },
            questions: { source: "selector", selector: { kind: "competency_questions", version: 1, tags: [] } },
            text: { source: "input", input: "subject" },
          },
          input_slots: {},
          parameters: {},
          propose: { output: "result", title: "A table", as: { kind: "artifact", name: "Table", item: { role: "abbreviation_table" } } },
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
          { input: "table", selector: "item", targets: [{ by: "item", item: "0192f0e2-bbbb-7000-8000-000000000001" }] },
          { input: "corpus", selector: "item", targets: [{ by: "role", role: "corpus_description" }] },
          {
            input: "terms",
            selector: "ontology_terms",
            targets: [
              { by: "version", version: "0192f0e2-bbbb-7000-8000-000000000002@c0ffee" },
              { by: "role", role: "term_properties" },
            ],
          },
          { input: "questions", selector: "competency_questions", targets: [] },
        ],
        proposes: { by: "role", role: "abbreviation_table" },
      },
    });
  });

  it("reads an artifact and the Workflow that made it", () => {
    const madeBy = { workflow: "0192f0e2-aaaa-7000-8000-000000000003@c0ffee3", thread: null };
    expect(decodeProcessItem(itemBody("artifact", null, { made_by: madeBy }))).toMatchObject({ kind: "artifact", artifact: { madeBy } });
    expect(decodeProcessItem(itemBody("artifact", null))).toMatchObject({ kind: "artifact", artifact: { madeBy: null } });
    const byHand = { change_set_id: "0192f0e2-aaaa-7000-8000-000000000004", thread: null, workflow: null, origin_entries: [] };
    expect(decodeProcessItem(itemBody("artifact", null, { made_by: byHand }))).toMatchObject({ kind: "artifact", artifact: { madeBy: null } });
  });

  it("names every other kind by its reference, name and kind", () => {
    expect(decodeProcessItem(itemBody("label_list", { kind: "label_list" }))).toMatchObject({
      kind: "other",
      item: { reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1", kind: "label_list" },
    });
  });
});
