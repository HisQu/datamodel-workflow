import { describe, expect, it } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { StepDefinition } from "../../../api/content/authoring/stepDecoders";
import { workflowChanges, workflowGraphDiff } from "./workflowChanges";
import { keyFromName, workflowDraft, type Binding, type WorkflowDraftAction } from "./workflowDraft";
import { connectionAllowed } from "../graph/canvasEditing";
import { portHandle } from "./graphPorts";
import { bindableSources, bindRefusal, forwardBindings, inputsAccepting, stepPorts, subWorkflowPorts, type PortCatalogue } from "./workflowPorts";

/**
 * The demo's "Analyse a chapter", built from its parts (build-plan.md, steps 12 to 14):
 * the sub-workflow "Find tagged passages" exports `annotations` and `change_set`;
 * "Gather links" reads annotations; "Decide links" takes no change set. Fictional versions.
 */
const FIND = "0192f0e2-cccc-7000-8000-000000000001@f1";
const ANNOTATE = "0192f0e2-cccc-7000-8000-000000000002@a1";
const REVIEW = "0192f0e2-cccc-7000-8000-000000000003@r1";
const PROPOSE = "0192f0e2-cccc-7000-8000-000000000004@p1";
const GATHER = "0192f0e2-cccc-7000-8000-000000000005@g1";
const GATHER_NEXT = "0192f0e2-cccc-7000-8000-000000000005@g2";
const DECIDE = "0192f0e2-cccc-7000-8000-000000000006@d1";

const annotate: StepDefinition = {
  kind: "agent",
  name: "Annotate the chapter",
  description: "",
  prompt: "prompt@1",
  placeholders: {},
  inputs: {},
  skills: [],
  tools: { dmw: [], item_tools: [], skill_servers: [] },
  output: { kind: "annotations", label_list_placeholder: "labels", required: true, destination: "content_change_set" },
  session: { mode: "isolated" },
  context_compaction: { method: "none", version: 1, parameters: {} },
  requirements: [],
  limits: null,
};
const review: StepDefinition = { kind: "human", name: "Review", description: "", instructions: "", inputs: { annotations: { accepts: ["annotations"], required: true } }, response: { kind: "review_output", input: "annotations", comment: "optional" } };
const propose: StepDefinition = { ...annotate, name: "Propose", output: { kind: "change_set", allowed_item_kinds: ["ontology_module"], required: true } };
const gather: StepDefinition = { ...annotate, name: "Gather links", inputs: { annotations: { accepts: ["annotations"], required: false } }, output: { kind: "text" } };
const decide: StepDefinition = { kind: "human", name: "Decide links", description: "", instructions: "", inputs: { links: { accepts: ["text"], required: true } }, response: { kind: "text" } };

const FIND_WORKFLOW: WorkflowContent = {
  kind: "workflow",
  name: "Find tagged passages",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "annotate", role: "main", step: ANNOTATE, start: "automatic", input_bindings: {} },
    { key: "review", role: "main", step: REVIEW, start: "automatic", input_bindings: { annotations: { from_step: "annotate", part: "result" } } },
    { key: "propose", role: "main", step: PROPOSE, start: "automatic", input_bindings: {} },
  ],
  exports: { annotations: { from_step: "review", part: "result" }, change_set: { from_step: "propose", part: "result" } },
  derived_from: null,
};

const INNER: PortCatalogue = new Map([
  [ANNOTATE, stepPorts(annotate, null)],
  [REVIEW, stepPorts(review, null)],
  [PROPOSE, stepPorts(propose, null)],
]);
const PORTS: PortCatalogue = new Map([
  [FIND, subWorkflowPorts(FIND_WORKFLOW, INNER)],
  [GATHER, stepPorts(gather, null)],
  [GATHER_NEXT, stepPorts(gather, null)],
  [DECIDE, stepPorts(decide, null)],
]);

const BASE: WorkflowContent = {
  kind: "workflow",
  name: "Analyse a chapter",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "gather_links", role: "main", step: GATHER, start: "automatic", input_bindings: {} },
    { key: "decide_links", role: "main", step: DECIDE, start: "on_request", input_bindings: { links: { from_step: "gather_links", part: "answer" } } },
  ],
  exports: {},
  derived_from: null,
};

function apply(definition: WorkflowContent, ...actions: WorkflowDraftAction[]): WorkflowContent {
  return actions.reduce(workflowDraft, definition);
}

describe("workflowDraft", () => {
  it("adds a sub-workflow before the pipeline when it is an input, and binds its export", () => {
    const draft = apply(
      BASE,
      { type: "add", use: { kind: "workflow", reference: FIND }, role: "input", name: "Find tagged passages" },
      { type: "bind", key: "gather_links", slot: "annotations", from: { from_step: "find_tagged_passages", part: "annotations" } },
      { type: "setStart", key: "decide_links", start: "automatic" },
      { type: "setExport", name: "links", from: { from_step: "decide_links", part: "comment" } },
    );
    expect(draft.steps.map((step) => step.key)).toEqual(["find_tagged_passages", "gather_links", "decide_links"]);
    expect(draft.steps[0]).toEqual({ key: "find_tagged_passages", role: "input", workflow: FIND });
    expect(draft.steps[1]).toMatchObject({ input_bindings: { annotations: { from_step: "find_tagged_passages", part: "annotations" } } });
    expect(draft.steps[2]).toMatchObject({ start: "automatic" });
    expect(draft.exports).toEqual({ links: { from_step: "decide_links", part: "comment" } });
  });

  it("removes a step with the bindings and exports that named it", () => {
    const draft = apply(BASE, { type: "setExport", name: "found", from: { from_step: "gather_links", part: "answer" } }, { type: "remove", key: "gather_links" });
    expect(draft.steps).toEqual([{ key: "decide_links", role: "main", step: DECIDE, start: "on_request", input_bindings: {} }]);
    expect(draft.exports).toEqual({});
  });

  // Spec: W-22. A condition naming a removed step goes with it, so the save is not refused.
  it("removes a step with the outcome conditions that named it, and the declaration with the last one", () => {
    const declared: WorkflowContent = {
      ...BASE,
      outcome_conditions: [
        { kind: "check_passes", step: "gather_links", part: "report" },
        { kind: "choice_made", step: "decide_links", choice: "keep" },
      ],
    };
    expect(apply(declared, { type: "remove", key: "gather_links" }).outcome_conditions).toEqual([{ kind: "choice_made", step: "decide_links", choice: "keep" }]);
    expect(apply(declared, { type: "remove", key: "gather_links" }, { type: "remove", key: "decide_links" })).not.toHaveProperty("outcome_conditions");
  });

  it("moves, re-pins and unbinds", () => {
    const draft = apply(BASE, { type: "move", key: "decide_links", before: "gather_links" }, { type: "repin", from: GATHER, to: GATHER_NEXT }, { type: "unbind", key: "decide_links", slot: "links" });
    expect(draft.steps.map((step) => step.key)).toEqual(["decide_links", "gather_links"]);
    expect(draft.steps[1]).toMatchObject({ step: GATHER_NEXT });
    expect(draft.steps[0]).toMatchObject({ input_bindings: {} });
  });

  it("re-pins every placement of the saved step's version, and only those (WD-1+3 D-8)", () => {
    // B's cascade gives all placements of the source in a Workflow one copy; the editor's draft follows it.
    const twice = apply(BASE, { type: "add", use: { kind: "step", reference: GATHER }, role: "main", name: "Gather links" });
    const repinned = apply(twice, { type: "repin", from: GATHER, to: GATHER_NEXT });
    expect(repinned.steps.map((step) => ("step" in step ? step.step : step.workflow))).toEqual([GATHER_NEXT, DECIDE, GATHER_NEXT]);
  });

  it("derives unique keys from names", () => {
    expect(keyFromName("Gather links", new Set(["gather_links"]))).toBe("gather_links_2");
    expect(keyFromName("2. Prüfung", new Set())).toBe("step_2_prufung");
    expect(keyFromName("…", new Set())).toBe("step");
  });
});

describe("workflowPorts", () => {
  const withFind = apply(BASE, { type: "add", use: { kind: "workflow", reference: FIND }, role: "input", name: "find" });

  it("gives a sub-workflow its exports as output parts with the kinds of the parts they stand for", () => {
    expect(PORTS.get(FIND)?.outputs).toEqual({ annotations: ["annotations"], change_set: ["change_set"] });
  });

  it("refuses a binding whose kinds do not fit, and names the inputs that would", () => {
    expect(bindRefusal(withFind, PORTS, "decide_links", "links", { from_step: "find", part: "change_set" })).toBe("kindsDoNotFit");
    expect(inputsAccepting(withFind, PORTS, ["change_set"])).toEqual([]);
    expect(bindRefusal(withFind, PORTS, "gather_links", "annotations", { from_step: "find", part: "annotations" })).toBeNull();
  });

  // Spec: F113: a line drawn on the canvas snaps only where the output may fill the input.
  it("lets a drawn line land only where the editor's rule binds it", () => {
    const editing = { canBind: (key: string, slot: string, from: Binding) => bindRefusal(withFind, PORTS, key, slot, from) === null };
    const line = (part: string, key: string, slot: string) => ({ source: "find", target: key, sourceHandle: portHandle.output(part), targetHandle: portHandle.input(slot) });
    expect(connectionAllowed(line("annotations", "gather_links", "annotations"), editing)).toBe(true);
    expect(connectionAllowed(line("change_set", "decide_links", "links"), editing)).toBe(false);
    expect(connectionAllowed({ source: "find", target: "gather_links", sourceHandle: portHandle.input("annotations"), targetHandle: portHandle.input("annotations") }, editing)).toBe(false);
  });

  it("refuses later sources, the step itself and unknown slots", () => {
    expect(bindRefusal(withFind, PORTS, "gather_links", "annotations", { from_step: "decide_links", part: "comment" })).toBe("notEarlier");
    expect(bindRefusal(withFind, PORTS, "gather_links", "annotations", { from_step: "gather_links", part: "answer" })).toBe("sameStep");
    expect(bindRefusal(withFind, PORTS, "gather_links", "nothing", { from_step: "find", part: "annotations" })).toBe("noSuchSlot");
  });

  it("offers exactly the earlier parts that fit", () => {
    expect(bindableSources(withFind, PORTS, "decide_links", "links")).toEqual([{ from_step: "gather_links", part: "answer" }]);
    expect(bindableSources(withFind, PORTS, "gather_links", "annotations")).toEqual([{ from_step: "find", part: "annotations" }]);
  });

  it("flags bindings that point forward after a move", () => {
    const moved = apply(withFind, { type: "move", key: "decide_links", before: "gather_links" });
    expect(forwardBindings(moved)).toEqual([{ key: "decide_links", slot: "links" }]);
  });
});

describe("workflowChanges", () => {
  const draft = apply(
    BASE,
    { type: "add", use: { kind: "workflow", reference: FIND }, role: "main", name: "find" },
    { type: "move", key: "find", before: "gather_links" },
    { type: "bind", key: "gather_links", slot: "annotations", from: { from_step: "find", part: "annotations" } },
    { type: "setStart", key: "decide_links", start: "automatic" },
    { type: "setExport", name: "links", from: { from_step: "decide_links", part: "comment" } },
  );

  it("lists what a draft changes in the Workflow's own words", () => {
    expect(workflowChanges(BASE, draft)).toEqual([
      { kind: "stepAdded", key: "find", reference: FIND, role: "main", subWorkflow: true },
      { kind: "bindingAdded", key: "gather_links", slot: "annotations", from: { from_step: "find", part: "annotations" } },
      { kind: "startChanged", key: "decide_links", before: "on_request", after: "automatic" },
      { kind: "exportAdded", name: "links", from: { from_step: "decide_links", part: "comment" } },
    ]);
    expect(workflowChanges(BASE, BASE)).toEqual([]);
  });

  // WD-1+3 D-9: the Workflow's own name or description, in either language, is a change worth saving.
  it("counts a changed name or translation as a change", () => {
    expect(workflowChanges(BASE, { ...BASE, translations: { de: { name: "Verknüpfen", description: "Verknüpft Einträge." } } })).toEqual([{ kind: "textsChanged" }]);
  });

  it("draws added, changed and removed steps and bindings in pipeline order", () => {
    const diff = workflowGraphDiff(BASE, draft);
    expect(diff.nodes.map((node) => `${node.status} ${node.key}`)).toEqual(["added find", "same gather_links", "changed decide_links"]);
    const removed = workflowGraphDiff(draft, apply(draft, { type: "remove", key: "gather_links" }));
    expect(removed.nodes.map((node) => `${node.status} ${node.key}`)).toEqual(["same find", "removed gather_links", "same decide_links"]);
    expect(removed.edges.map((edge) => `${edge.status} ${edge.key}.${edge.slot}`)).toEqual(["removed gather_links.annotations", "removed decide_links.links"]);
  });
});
