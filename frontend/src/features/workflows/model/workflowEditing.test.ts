import { describe, expect, it } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { StepPorts } from "../../../api/content/processDefinitions";
import { workflowChanges, workflowGraphDiff } from "./workflowChanges";
import { keyFromName, referenceOf, workflowDraft, type Binding, type WorkflowDraftAction } from "./workflowDraft";
import { connectionAllowed } from "../graph/canvasEditing";
import { portHandle } from "./graphPorts";
import { bindableSources, bindRefusal, inputsAccepting, subWorkflowPorts, type PortCatalogue } from "./workflowPorts";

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

/** Each step's ports as module B serves them with its version (`output_part_kinds`). */
const annotate: StepPorts = { inputs: {}, outputs: { answer: ["text"], result: ["annotations"] } };
const review: StepPorts = {
  inputs: { annotations: { accepts: ["annotations"], required: true } },
  outputs: { comment: ["text"], result: ["annotations"] },
};
const propose: StepPorts = { inputs: {}, outputs: { answer: ["text"], result: ["change_set"] } };
const gather: StepPorts = {
  inputs: { annotations: { accepts: ["annotations"], required: false } },
  outputs: { answer: ["text"] },
};
const decide: StepPorts = { inputs: { links: { accepts: ["text"], required: true } }, outputs: { comment: ["text"] } };

const FIND_WORKFLOW: WorkflowContent = {
  kind: "workflow",
  name: "Find tagged passages",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "annotate", role: "main", step: ANNOTATE, start: "automatic", input_bindings: {} },
    {
      key: "review",
      role: "main",
      step: REVIEW,
      start: "automatic",
      input_bindings: { annotations: { from_step: "annotate", part: "result" } },
    },
    { key: "propose", role: "main", step: PROPOSE, start: "automatic", input_bindings: {} },
  ],
  exports: {
    annotations: { from_step: "review", part: "result" },
    change_set: { from_step: "propose", part: "result" },
  },
  derived_from: null,
};

const INNER: PortCatalogue = new Map([
  [ANNOTATE, annotate],
  [REVIEW, review],
  [PROPOSE, propose],
]);
const PORTS: PortCatalogue = new Map([
  [FIND, subWorkflowPorts(FIND_WORKFLOW, INNER)],
  [GATHER, gather],
  [GATHER_NEXT, gather],
  [DECIDE, decide],
]);

const BASE: WorkflowContent = {
  kind: "workflow",
  name: "Analyse a chapter",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "gather_links", role: "main", step: GATHER, start: "automatic", input_bindings: {} },
    {
      key: "decide_links",
      role: "main",
      step: DECIDE,
      start: "on_request",
      input_bindings: { links: { from_step: "gather_links", part: "answer" } },
    },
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
      {
        type: "bind",
        key: "gather_links",
        slot: "annotations",
        from: { from_step: "find_tagged_passages", part: "annotations" },
      },
      { type: "setStart", key: "decide_links", start: "automatic" },
      { type: "setExport", name: "links", from: { from_step: "decide_links", part: "comment" } },
    );
    expect(draft.steps.map((step) => step.key)).toEqual(["find_tagged_passages", "gather_links", "decide_links"]);
    expect(draft.steps[0]).toEqual({ key: "find_tagged_passages", role: "input", workflow: FIND });
    expect(draft.steps[1]).toMatchObject({
      input_bindings: { annotations: { from_step: "find_tagged_passages", part: "annotations" } },
    });
    expect(draft.steps[2]).toMatchObject({ start: "automatic" });
    expect(draft.exports).toEqual({ links: { from_step: "decide_links", part: "comment" } });
  });

  it("removes a step with the bindings and exports that named it", () => {
    const draft = apply(
      BASE,
      { type: "setExport", name: "found", from: { from_step: "gather_links", part: "answer" } },
      { type: "remove", key: "gather_links" },
    );
    expect(draft.steps).toEqual([
      { key: "decide_links", role: "main", step: DECIDE, start: "on_request", input_bindings: {} },
    ]);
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
    expect(apply(declared, { type: "remove", key: "gather_links" }).outcome_conditions).toEqual([
      { kind: "choice_made", step: "decide_links", choice: "keep" },
    ]);
    expect(
      apply(declared, { type: "remove", key: "gather_links" }, { type: "remove", key: "decide_links" }),
    ).not.toHaveProperty("outcome_conditions");
  });

  it("moves, re-pins and unbinds", () => {
    const draft = apply(
      BASE,
      { type: "move", key: "decide_links", before: "gather_links" },
      { type: "repin", from: GATHER, to: GATHER_NEXT },
      { type: "unbind", key: "decide_links", slot: "links" },
    );
    expect(draft.steps.map((step) => step.key)).toEqual(["decide_links", "gather_links"]);
    expect(draft.steps[1]).toMatchObject({ step: GATHER_NEXT });
    expect(draft.steps[0]).toMatchObject({ input_bindings: {} });
  });

  it("re-pins every placement of the saved step's version, and only those (WD-1+3 D-8)", () => {
    // B's cascade gives all placements of the source in a Workflow one copy; the editor's draft follows it.
    const twice = apply(BASE, {
      type: "add",
      use: { kind: "step", reference: GATHER },
      role: "main",
      name: "Gather links",
    });
    const repinned = apply(twice, { type: "repin", from: GATHER, to: GATHER_NEXT });
    expect(repinned.steps.map(referenceOf)).toEqual([GATHER_NEXT, DECIDE, GATHER_NEXT]);
  });

  it("derives unique keys from names", () => {
    expect(keyFromName("Gather links", new Set(["gather_links"]))).toBe("gather_links_2");
    expect(keyFromName("2. Prüfung", new Set())).toBe("step_2_prufung");
    expect(keyFromName("…", new Set())).toBe("step");
  });
});

describe("workflowPorts", () => {
  const withFind = apply(BASE, {
    type: "add",
    use: { kind: "workflow", reference: FIND },
    role: "input",
    name: "find",
  });

  it("gives a sub-workflow its exports as output parts with the kinds of the parts they stand for", () => {
    expect(PORTS.get(FIND)?.outputs).toEqual({ annotations: ["annotations"], change_set: ["change_set"] });
  });

  it("refuses a binding whose kinds do not fit, and names the inputs that would", () => {
    expect(bindRefusal(withFind, PORTS, "decide_links", "links", { from_step: "find", part: "change_set" })).toBe(
      "kindsDoNotFit",
    );
    expect(inputsAccepting(withFind, PORTS, ["change_set"])).toEqual([]);
    expect(
      bindRefusal(withFind, PORTS, "gather_links", "annotations", { from_step: "find", part: "annotations" }),
    ).toBeNull();
    // offers exactly the earlier parts that fit.
    expect(bindableSources(withFind, PORTS, "decide_links", "links")).toEqual([
      { from_step: "gather_links", part: "answer" },
    ]);
    expect(bindableSources(withFind, PORTS, "gather_links", "annotations")).toEqual([
      { from_step: "find", part: "annotations" },
    ]);
  });

  // Spec: F113: a line drawn on the canvas snaps only where the output may fill the input.
  it("lets a drawn line land only where the editor's rule binds it", () => {
    const editing = {
      canBind: (key: string, slot: string, from: Binding) => bindRefusal(withFind, PORTS, key, slot, from) === null,
    };
    const line = (part: string, key: string, slot: string) => ({
      source: "find",
      target: key,
      sourceHandle: portHandle.output(part),
      targetHandle: portHandle.input(slot),
    });
    expect(connectionAllowed(line("annotations", "gather_links", "annotations"), editing)).toBe(true);
    expect(connectionAllowed(line("change_set", "decide_links", "links"), editing)).toBe(false);
    expect(
      connectionAllowed(
        {
          source: "find",
          target: "gather_links",
          sourceHandle: portHandle.input("annotations"),
          targetHandle: portHandle.input("annotations"),
        },
        editing,
      ),
    ).toBe(false);
  });

  it("refuses later sources, the step itself and unknown slots", () => {
    expect(
      bindRefusal(withFind, PORTS, "gather_links", "annotations", { from_step: "decide_links", part: "comment" }),
    ).toBe("notEarlier");
    expect(
      bindRefusal(withFind, PORTS, "gather_links", "annotations", { from_step: "gather_links", part: "answer" }),
    ).toBe("sameStep");
    expect(bindRefusal(withFind, PORTS, "gather_links", "nothing", { from_step: "find", part: "annotations" })).toBe(
      "noSuchSlot",
    );
  });

  // Spec: ADR-0043 D6 (Sol r2 R2-1, r3): what a use that binds abstract steps exports depends on its bindings, nested however deep, which only module B resolves, so the editor does not refuse it on kinds.
  it("leaves the kinds of a binding use's exports to the server, nested too", () => {
    const SKELETON = "0192f0e2-cccc-7000-8000-000000000007@s1";
    const SPECIALISED = "0192f0e2-cccc-7000-8000-000000000008@w1";
    const skeleton: WorkflowContent = {
      ...FIND_WORKFLOW,
      name: "Develop a result",
      steps: [
        {
          key: "produce",
          role: "main",
          accepts: ["https://w3id.org/hisqu/dmw/process#StepDefinition"],
          required: true,
          start: "automatic",
          input_bindings: {},
          label: "Produce",
          description: "",
        },
      ],
      exports: { result: { from_step: "produce", part: "result" } },
    };
    const develop = {
      key: "develop",
      role: "main",
      workflow: SKELETON,
      definitions: { produce: { definition: ANNOTATE } },
    } as const;
    const specialised: WorkflowContent = {
      ...FIND_WORKFLOW,
      name: "Annotate",
      steps: [develop],
      exports: { result: { from_step: "develop", part: "result" } },
    };
    const withSkeleton: PortCatalogue = new Map([...PORTS, [SKELETON, subWorkflowPorts(skeleton, INNER)]]);
    const ports: PortCatalogue = new Map([...withSkeleton, [SPECIALISED, subWorkflowPorts(specialised, withSkeleton)]]);
    const direct: WorkflowContent = { ...BASE, steps: [develop, ...BASE.steps] };
    const nested: WorkflowContent = {
      ...BASE,
      steps: [{ key: "annotate", role: "main", workflow: SPECIALISED }, ...BASE.steps],
    };

    expect(bindRefusal(direct, ports, "decide_links", "links", { from_step: "develop", part: "result" })).toBeNull();
    expect(bindRefusal(nested, ports, "decide_links", "links", { from_step: "annotate", part: "result" })).toBeNull();
    expect(bindableSources(nested, ports, "decide_links", "links")).toContainEqual({
      from_step: "annotate",
      part: "result",
    });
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
      { kind: "stepAdded", key: "find", use: { kind: "workflow", reference: FIND }, role: "main" },
      {
        kind: "bindingAdded",
        key: "gather_links",
        slot: "annotations",
        from: { from_step: "find", part: "annotations" },
      },
      { kind: "startChanged", key: "decide_links", before: "on_request", after: "automatic" },
      { kind: "exportAdded", name: "links", from: { from_step: "decide_links", part: "comment" } },
    ]);
    expect(workflowChanges(BASE, BASE)).toEqual([]);
  });

  // Spec: AU-8, a review shows what a change set changes; ADR-0043 D9, a binding changes only by a new Workflow version, so a rebinding is a change of its use.
  it("lists what a sub-workflow use binds to an abstract step as a change of that use", () => {
    const use = (definitions: Readonly<Record<string, { definition: string }>>): WorkflowContent => ({
      ...BASE,
      steps: [...BASE.steps, { key: "develop", role: "main", workflow: FIND, definitions }],
    });
    const before = use({ produce: { definition: GATHER } });
    const after = use({ produce: { definition: GATHER_NEXT }, review: { definition: DECIDE } });
    expect(workflowChanges(before, after)).toEqual([
      { kind: "definitionBound", key: "develop", abstractStep: "produce", before: GATHER, after: GATHER_NEXT },
      { kind: "definitionBound", key: "develop", abstractStep: "review", before: null, after: DECIDE },
    ]);
    expect(workflowGraphDiff(before, after).nodes.map((node) => `${node.status} ${node.key}`)).toContain(
      "changed develop",
    );
  });

  // WD-1+3 D-9: the Workflow's own name or description, in either language, is a change worth saving.
  it("counts a changed name or translation as a change", () => {
    expect(
      workflowChanges(BASE, {
        ...BASE,
        translations: { de: { name: "Verknüpfen", description: "Verknüpft Einträge." } },
      }),
    ).toEqual([{ kind: "textsChanged" }]);
  });

  it("draws added, changed and removed steps and bindings in pipeline order", () => {
    const diff = workflowGraphDiff(BASE, draft);
    expect(diff.nodes.map((node) => `${node.status} ${node.key}`)).toEqual([
      "added find",
      "same gather_links",
      "changed decide_links",
    ]);
    const removed = workflowGraphDiff(draft, apply(draft, { type: "remove", key: "gather_links" }));
    expect(removed.nodes.map((node) => `${node.status} ${node.key}`)).toEqual([
      "same find",
      "removed gather_links",
      "same decide_links",
    ]);
    expect(removed.edges.map((edge) => `${edge.status} ${edge.key}.${edge.slot}`)).toEqual([
      "removed gather_links.annotations",
      "removed decide_links.links",
    ]);
  });
});
