import { describe, expect, it } from "vitest";
import type { WorkflowContent, WorkflowInputDeclaration } from "../../../api/content/authoring/processContentDecoders";
import { askedChanges, workflowChanges } from "./workflowChanges";
import { settledInputs, workflowDraft, type WorkflowDraftAction } from "./workflowDraft";

/**
 * Spec (schema-authoring-new-user item 1; the rehearsal of 14 Dec, w34/w35): a person who makes a
 * process schema by hand gives a step's document input at each Run's start. Choosing "Asked at
 * the start" stores the input as a library schema's `declared_inputs` do (B's coverage counts
 * only a stored input as filling a slot), the draft keeps it although the schema was opened
 * storing none, and the change list names it, so it can be saved. "Not bound" takes it back,
 * also one the opened version stored (the hand-over of 14 Dec, number 5).
 * Fictional versions.
 */
const AGENT_STEP = "0192f0e2-eeee-7000-8000-000000000001@a1";
const DOCUMENT = { type: "https://w3id.org/hisqu/dmw/process#Document" };

function documentInput(destination: string): WorkflowInputDeclaration {
  return {
    name: "dokument",
    accepts: [DOCUMENT],
    required: true,
    default: null,
    label: "Dokument",
    description: "",
    destination,
  };
}

const NEW_SCHEMA: WorkflowContent = {
  kind: "workflow",
  name: "",
  description: "",
  structure: { kind: "sequence" },
  steps: [],
  exports: {},
  derived_from: null,
};
// B's list for the draft below: the letter's document input, which nothing fills.
const DECLARED = [documentInput("read_letter.dokument")];

function edited(opened: WorkflowContent, edits: readonly WorkflowDraftAction[]): WorkflowContent {
  return edits.reduce((draft, action) => settledInputs(workflowDraft(draft, action), draft, opened), opened);
}

const ADD_STEP: WorkflowDraftAction = {
  type: "add",
  use: { kind: "step", reference: AGENT_STEP },
  role: "main",
  name: "Read letter",
};

describe("a start input chosen in the editor", () => {
  it("is stored in a new schema and listed as a change", () => {
    const draft = edited(NEW_SCHEMA, [
      ADD_STEP,
      { type: "askAtStart", destination: "read_letter.dokument", declared: DECLARED },
    ]);
    expect(draft.declared_inputs).toEqual(DECLARED);
    expect(workflowChanges(NEW_SCHEMA, draft)).toContainEqual({
      kind: "startInputAdded",
      destination: "read_letter.dokument",
    });
  });

  it("is taken back by choosing no binding", () => {
    const draft = edited(NEW_SCHEMA, [
      ADD_STEP,
      { type: "askAtStart", destination: "read_letter.dokument", declared: DECLARED },
      { type: "unstore", destination: "read_letter.dokument" },
    ]);
    expect(draft.declared_inputs ?? []).toEqual([]);
    expect(workflowChanges(NEW_SCHEMA, draft).some((change) => change.kind === "startInputAdded")).toBe(false);
  });

  it("goes when a wire fills the input", () => {
    const withSource: WorkflowContent = {
      ...NEW_SCHEMA,
      steps: [{ key: "pick", role: "main", step: AGENT_STEP, start: "automatic", input_bindings: {} }],
    };
    const draft = edited(withSource, [
      ADD_STEP,
      { type: "askAtStart", destination: "read_letter.dokument", declared: DECLARED },
      { type: "bind", key: "read_letter", slot: "dokument", from: { from_step: "pick", part: "result" } },
    ]);
    expect(draft.declared_inputs).toBeUndefined();
  });

  it("is a change where a schema storing none had wired the input", () => {
    const opened: WorkflowContent = {
      ...NEW_SCHEMA,
      steps: [
        { key: "pick", role: "main", step: AGENT_STEP, start: "automatic", input_bindings: {} },
        {
          key: "read_letter",
          role: "main",
          step: AGENT_STEP,
          start: "automatic",
          input_bindings: { dokument: { from_step: "pick", part: "result" } },
        },
      ],
    };
    const draft = edited(opened, [
      { type: "unbind", key: "read_letter", slot: "dokument" },
      { type: "askAtStart", destination: "read_letter.dokument", declared: DECLARED },
    ]);
    expect(draft.declared_inputs).toEqual(DECLARED);
    expect(workflowChanges(opened, draft)).toContainEqual({
      kind: "startInputAdded",
      destination: "read_letter.dokument",
    });
  });

  it("is taken back where the opened version stored it, and stays out through later edits", () => {
    const stored: WorkflowContent = {
      ...NEW_SCHEMA,
      name: "Namen aus Briefen",
      steps: [{ key: "read_letter", role: "main", step: AGENT_STEP, start: "automatic", input_bindings: {} }],
      declared_inputs: DECLARED,
    };
    const draft = edited(stored, [
      { type: "unstore", destination: "read_letter.dokument" },
      { type: "setRole", key: "read_letter", role: "main" },
    ]);
    expect(draft.declared_inputs ?? []).toEqual([]);
    expect(workflowChanges(stored, draft)).toContainEqual({
      kind: "startInputRemoved",
      destination: "read_letter.dokument",
    });
  });

  it("is listed as removed where a later version no longer stores it", () => {
    const stored: WorkflowContent = {
      ...NEW_SCHEMA,
      steps: [{ key: "read_letter", role: "main", step: AGENT_STEP, start: "automatic", input_bindings: {} }],
      declared_inputs: DECLARED,
    };
    expect(workflowChanges(stored, { ...stored, declared_inputs: [] })).toEqual([
      { kind: "startInputRemoved", destination: "read_letter.dokument" },
    ]);
  });

  it("lists no start question for the Run's document, which B plans from the context (the walk of 14 Dec)", () => {
    const changes = [
      { kind: "startInputAdded", destination: "read_letter.subject" },
      { kind: "startInputAdded", destination: "read_letter.frage" },
    ] as const;
    expect(askedChanges(changes, new Set(["read_letter.subject"]))).toEqual([
      { kind: "startInputAdded", destination: "read_letter.frage" },
    ]);
  });
});
