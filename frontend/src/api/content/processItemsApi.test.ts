import { describe, expect, it } from "vitest";
import { decodeProcessItem } from "./processItemsApi";
import { newStepDefinition } from "../../features/processAuthoring/steps/stepDefinitions";

// Fictional item versions in the shapes of `GET /content/items/{ref}`.
const STEP_REFERENCE = "0192f0e2-aaaa-7000-8000-00000000000a@b10b0001";

function itemBody(kind: string, definition: unknown, extra: Record<string, unknown> = {}) {
  return { reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1", kind, name: "Fictional", rdf: null, competency_question: null, definition, ...extra };
}

describe("decodeProcessItem", () => {
  // Spec: T-1b/P-21: display instructions are translated; the editor keeps source words.
  it("reads person-step display instructions separately from the source", () => {
    const definition = newStepDefinition("human", "Fictional step", "");
    const item = decodeProcessItem(itemBody("step", { kind: "step", definition }, { instructions: "Prüfen Sie den Text." }));
    expect(item.kind === "step" ? [item.step.instructions, item.step.definition] : null).toEqual(["Prüfen Sie den Text.", definition]);
  });
  // Spec: F102 CP-04: a step's ports are module B's, served with its version, every response's
  // parts included (a curator's review of a change set gives its decision and the change set).
  it("reads the ports module B serves with a step version, and none where it serves none", () => {
    const definition = newStepDefinition("human", "Fictional step", "");
    const ports = { inputs: { change: { accepts: ["change_set"], required: true } }, outputs: { comment: ["text"], choice: ["choice"], result: ["change_set"] } };
    const read = (extra: Record<string, unknown>) => decodeProcessItem(itemBody("step", { kind: "step", definition }, extra));
    const items = [read({ ports }), read({ ports: { inputs: {}, outputs: null } }), read({})];
    expect(items.map((item) => (item.kind === "step" ? item.step.ports : undefined))).toEqual([ports, { inputs: {}, outputs: null }, null]);
  });
  // Spec: RL-2: Thread step labels use the server's display words; editing keeps source text. P-21 (Sol German names
  // S-detail): a Workflow's view shows the name and description the server gives in the person's language.
  const workflowDefinition = { kind: "workflow", name: "Fictional ingest", description: "Ingests fictional texts.", structure: { kind: "sequence" }, steps: [], exports: {}, derived_from: null };
  it.each([
    ...(["agent", "human", "tool", "talk"] as const).map((kind) => {
      const definition = newStepDefinition(kind, "Fictional step", "Works on fictional text.");
      return [`${kind} step`, itemBody("step", { kind: "step", definition }, { name: "Fiktiver Schritt", description: "Bearbeitet fiktiven Text." }), ["Fiktiver Schritt", "Bearbeitet fiktiven Text.", definition]] as const;
    }),
    ["Workflow", itemBody("workflow", workflowDefinition, { name: "Fiktiv einlesen", description: "Liest fiktive Texte ein." }), ["Fiktiv einlesen", "Liest fiktive Texte ein."]] as const,
  ])("shows the localized %s without rewriting its definition", (_kind, body, shown) => {
    const item = decodeProcessItem(body);
    const words = item.kind === "step" ? [item.step.name, item.step.description, item.step.definition] : item.kind === "workflow" ? [item.workflow.name, item.workflow.description] : null;
    expect(words).toEqual(shown);
  });

  it("reads a dmw-workflow/1 as a pipeline of main steps", () => {
    const item = decodeProcessItem(
      itemBody("workflow", {
        kind: "workflow",
        name: "Old",
        description: "",
        structure: { kind: "sequence" },
        steps: [{ key: "annotate", step: STEP_REFERENCE, start: "automatic", input_bindings: {} }],
        derived_from: null,
      }, { name: "Old" }),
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
      { kind: "workflow", key: "prepare", role: "input", workflow: "0192f0e2-aaaa-7000-8000-000000000002@c0ffee2", inputBindings: {}, definitions: {} },
      { kind: "step", key: "annotate", role: "main", step: STEP_REFERENCE, start: "on_request", inputBindings: { text: { fromStep: "prepare", part: "expanded" } } },
    ]);
    expect(item.kind === "workflow" ? item.workflow.exports : null).toEqual({ result: { fromStep: "annotate", part: "result" } });
  });

  it("names every other kind by its reference, name and kind", () => {
    expect(decodeProcessItem(itemBody("label_list", { kind: "label_list" }))).toMatchObject({
      kind: "other",
      item: { reference: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1", kind: "label_list" },
    });
  });
});
