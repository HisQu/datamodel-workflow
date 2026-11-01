import { describe, expect, it } from "vitest";
import type { WorkflowContent, WorkflowInputDeclaration } from "../../../api/content/authoring/processContentDecoders";
import { workflowChanges } from "./workflowChanges";
import { settledInputs, workflowDraft, type WorkflowDraftAction } from "./workflowDraft";

/**
 * Spec (WD-1+3 S4-G1, orchestrator 31 Oct 15:21): an open required input gets a Workflow
 * default in the editor. Module B owns which inputs a Workflow stores: a Workflow that stores
 * none yet stores B's list for the draft with that one default, so every other input B derives
 * stays exposed; one that stores them changes only that entry. The change list names the
 * default, so the draft can be saved. A removed step takes its stored inputs with it.
 * Fictional versions.
 */
const CHECK = "0192f0e2-dddd-7000-8000-000000000001@c1";
const TEXT = { type: "http://www.w3.org/2001/XMLSchema#string" };

function input(destination: string, defaultValue: unknown = null): WorkflowInputDeclaration {
  return { name: destination.replace(".", "_"), accepts: [TEXT], required: true, default: defaultValue, label: "Draft", description: "", destination };
}

const OPENED: WorkflowContent = {
  kind: "workflow",
  name: "Check fictional drafts",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "first", role: "main", step: CHECK, start: "automatic", input_bindings: {} },
    { key: "second", role: "main", step: CHECK, start: "automatic", input_bindings: {} },
  ],
  exports: {},
  derived_from: null,
};
// B's list for the opened draft: both open inputs, as reading it derives them.
const DECLARED = [input("first.draft"), input("second.draft")];

describe("a Workflow default given in the editor", () => {
  it("stores B's list with that default where the Workflow stores none yet", () => {
    const given = workflowDraft(OPENED, { type: "setDefault", destination: "first.draft", value: "A fictional draft.", declared: DECLARED });
    expect(given.declared_inputs).toEqual([input("first.draft", "A fictional draft."), input("second.draft")]);
    expect(workflowChanges(OPENED, given)).toEqual([{ kind: "defaultAdded", destination: "first.draft", value: "A fictional draft." }]);
  });

  it("changes only that entry where the Workflow stores its inputs", () => {
    const stored: WorkflowContent = { ...OPENED, declared_inputs: [input("first.draft", "Old."), input("second.draft")] };
    const changed = workflowDraft(stored, { type: "setDefault", destination: "first.draft", value: "New.", declared: null });
    expect(changed.declared_inputs).toEqual([input("first.draft", "New."), input("second.draft")]);
    expect(workflowChanges(stored, changed)).toEqual([{ kind: "defaultChanged", destination: "first.draft", before: "Old.", after: "New." }]);
    const removed = workflowDraft(changed, { type: "setDefault", destination: "first.draft", value: null, declared: null });
    expect(workflowChanges(stored, removed)).toEqual([{ kind: "defaultRemoved", destination: "first.draft", value: "Old." }]);
  });

  it("stores nothing for an input B doesn't list, or for no default", () => {
    expect(workflowDraft(OPENED, { type: "setDefault", destination: "first.other", value: "A value.", declared: DECLARED })).toBe(OPENED);
    expect(workflowDraft(OPENED, { type: "setDefault", destination: "first.draft", value: null, declared: DECLARED })).toBe(OPENED);
  });

  it("leaves no change behind when the input is wired again (Sol r1)", () => {
    const wired: WorkflowContent = { ...OPENED, steps: [{ key: "first", role: "main", step: CHECK, start: "automatic", input_bindings: {} }, { key: "second", role: "main", step: CHECK, start: "automatic", input_bindings: { draft: { from_step: "first", part: "result" } } }] };
    const edits: readonly WorkflowDraftAction[] = [
      { type: "unbind", key: "second", slot: "draft" },
      { type: "setDefault", destination: "second.draft", value: "A fictional draft.", declared: DECLARED },
      { type: "setDefault", destination: "second.draft", value: null, declared: DECLARED },
      { type: "bind", key: "second", slot: "draft", from: { from_step: "first", part: "result" } },
    ];
    const edited = edits.reduce((draft, action) => settledInputs(workflowDraft(draft, action), wired), wired);
    expect(edited).toEqual(wired);
    expect(workflowChanges(wired, edited)).toEqual([]);
  });

  it("drops a stored input a wire now fills", () => {
    const stored: WorkflowContent = { ...OPENED, declared_inputs: [input("first.draft", "A."), input("second.draft")] };
    const bound = workflowDraft(stored, { type: "bind", key: "second", slot: "draft", from: { from_step: "first", part: "result" } });
    expect(bound.declared_inputs).toEqual([input("first.draft", "A.")]);
  });

  it("keeps newer edits when B's list is a check behind the draft (Sol r1)", () => {
    const stored: WorkflowContent = { ...OPENED, declared_inputs: [input("first.draft", "A.")] };
    // B's list from a check before the first default changed and before `second` was removed.
    const behind = [input("first.draft", "A."), input("second.draft"), input("third.draft")];
    const withThird: WorkflowContent = { ...stored, steps: [...stored.steps, { key: "third", role: "main", step: CHECK, start: "automatic", input_bindings: {} }] };
    const edits: readonly WorkflowDraftAction[] = [
      { type: "setDefault", destination: "first.draft", value: "New.", declared: behind },
      { type: "remove", key: "second" },
      { type: "setDefault", destination: "third.draft", value: "Third.", declared: behind },
    ];
    const edited = edits.reduce((draft, action) => workflowDraft(draft, action), withThird);
    expect(edited.declared_inputs).toEqual([input("first.draft", "New."), input("third.draft", "Third.")]);
  });

  it("goes with its step when the step is removed", () => {
    const given = workflowDraft(OPENED, { type: "setDefault", destination: "first.draft", value: "A fictional draft.", declared: DECLARED });
    expect(workflowDraft(given, { type: "remove", key: "first" }).declared_inputs).toEqual([input("second.draft")]);
    expect(workflowDraft(OPENED, { type: "remove", key: "first" })).not.toHaveProperty("declared_inputs");
  });
});
