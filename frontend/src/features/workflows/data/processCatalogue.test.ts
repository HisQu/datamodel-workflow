import { describe, expect, it } from "vitest";
import type { ToolStepDefinition } from "../../../api/content/authoring/stepDecoders";
import type { WorkflowDefinition } from "../../../api/content/processDefinitions";
import { stepSummaryOf, type ListedItem, type ProcessItem } from "../../../api/content/processItemsApi";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  CORPUS_DESCRIPTION,
  CORPUS_ITEM,
  GUIDELINE,
  GUIDELINE_ITEM,
  LABEL_LIST,
  LABEL_LIST_ITEM,
  EXPAND_TOOL,
  PREPARE_SUBJECT,
  RUN_CHECKS,
  STEPS,
  TOOLS,
  WORKFLOWS,
} from "../model/processFixtures";
import { loadProcess, MAXIMUM_PROCESS_READS, type ProcessReader } from "./processCatalogue";

const BINDINGS_REFERENCE = "0192f0e2-bbbb-7000-8000-0000000000b1@b1nd1n9";

interface FixtureOptions {
  readonly guideline?: typeof GUIDELINE;
  readonly roles?: ReadonlyMap<string, string>;
}

function fixtureReader(
  reads: string[],
  {
    guideline = GUIDELINE,
    roles = new Map([
      ["corpus_description", CORPUS_ITEM],
      ["label_list", LABEL_LIST_ITEM],
    ]),
  }: FixtureOptions = {},
): ProcessReader {
  const items = new Map<string, ProcessItem>([
    ...WORKFLOWS.map((workflow) => [workflow.reference, { kind: "workflow", workflow }] as const),
    ...STEPS.map((step) => [step.reference, { kind: "step", step }] as const),
    [guideline.reference, { kind: "artifact", artifact: guideline }],
    [CORPUS_DESCRIPTION.reference, { kind: "artifact", artifact: CORPUS_DESCRIPTION }],
    [LABEL_LIST.reference, { kind: "other", item: LABEL_LIST }],
    [EXPAND_TOOL, { kind: "tool", tool: TOOLS[0] ?? missing() }],
  ]);
  const listing = new Map<string, ListedItem>([
    [GUIDELINE_ITEM, { kind: "artifact", reference: guideline.reference, name: guideline.name }],
    [CORPUS_ITEM, { kind: "artifact", reference: CORPUS_DESCRIPTION.reference, name: CORPUS_DESCRIPTION.name }],
    [LABEL_LIST_ITEM, { kind: "label_list", reference: LABEL_LIST.reference, name: LABEL_LIST.name }],
  ]);
  return {
    readItem: (reference) => {
      reads.push(reference);
      return Promise.resolve(
        items.get(reference) ?? {
          kind: "other",
          item: { reference, name: reference, kind: "other", labelCount: null },
        },
      );
    },
    findLatestItems: (itemIds) => Promise.resolve(new Map([...listing].filter(([id]) => itemIds.has(id)))),
    findRoleBindings: () => Promise.resolve({ reference: BINDINGS_REFERENCE, roles }),
    listWorkflows: () => Promise.resolve(WORKFLOWS.map((workflow) => workflow.reference)),
    readBuiltInTools: () =>
      Promise.resolve(
        new Map(TOOLS.filter((tool) => tool.reference === RUN_CHECKS).map((tool) => [tool.reference, tool])),
      ),
    readDmwToolTitles: () => Promise.resolve(new Map([["read_source_text", "Read a document"]])),
    readSelectorValueKinds: () => Promise.resolve(new Map([["label_list@1", null]])),
    countItemsByKind: () => Promise.resolve(new Map([["competency_question", 4]])),
    readVersions: (references) =>
      Promise.resolve(
        new Map(
          references.filter((reference) => reference === LABEL_LIST.reference).map((reference) => [reference, "2.1.0"]),
        ),
      ),
  };
}

function missing(): never {
  throw new Error("fixture missing");
}

describe("loadProcess", () => {
  it("reads the Workflow, its steps and sub-workflows, the artifacts its steps read and the Workflows that made them", async () => {
    const reads: string[] = [];
    const { workflow, catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader(reads));
    expect(workflow.reference).toBe(ANNOTATE_AND_MODEL);
    expect([...catalogue.workflows.keys()].sort()).toEqual(
      [ANNOTATE_AND_MODEL, BUILD_GUIDELINE, PREPARE_SUBJECT].sort(),
    );
    expect(catalogue.steps.has("step-render@1")).toBe(true);
    expect(catalogue.artifacts.get(GUIDELINE_ITEM)).toEqual(GUIDELINE);
    expect(new Set(reads).size).toBe(reads.length);
  });

  it("resolves roles through the project's bindings, and reads a label list for its labels", async () => {
    const reads: string[] = [];
    const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader(reads));
    expect(catalogue.artifacts.get("role:corpus_description")).toEqual(CORPUS_DESCRIPTION);
    expect(catalogue.namedItems.get("role:label_list")).toEqual(LABEL_LIST);
    expect(reads).toContain(LABEL_LIST.reference);
    // The input cards' readable versions, where an item has one (F61).
    expect(catalogue.versions).toEqual(new Map([[LABEL_LIST.reference, "2.1.0"]]));
    // leaves a role the project does not bind unresolved.
    {
      const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader([], { roles: new Map() }));
      expect(catalogue.artifacts.has("role:corpus_description")).toBe(false);
      expect(catalogue.namedItems.has("role:label_list")).toBe(false);
    }
  });

  it("reads the tool of each tool step, built-in ones from the step catalogue, and the counts it needs", async () => {
    const reads: string[] = [];
    const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader(reads));
    expect([...catalogue.tools.keys()].sort()).toEqual([EXPAND_TOOL, RUN_CHECKS].sort());
    expect(reads).not.toContain(RUN_CHECKS);
    expect(catalogue.itemCounts?.get("competency_question")).toBe(4);
  });

  it("names an item of any kind a selector reads, such as a step", async () => {
    const reader = fixtureReader([]);
    const named: ProcessReader = {
      ...reader,
      readItem: (reference) =>
        reference === "abbreviation-table@1"
          ? Promise.resolve({ kind: "step", step: STEPS[0] ?? missing() })
          : reader.readItem(reference),
    };
    const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, named);
    expect(catalogue.namedItems.get("abbreviation-table@1")).toMatchObject({
      kind: "step",
      name: "Expand abbreviations",
    });
  });

  it("finds the Workflow that proposes an artifact made by hand", async () => {
    const byHand = { ...GUIDELINE, madeBy: null };
    const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader([], { guideline: byHand }));
    expect([...catalogue.declaredProducers]).toEqual([[GUIDELINE_ITEM, BUILD_GUIDELINE]]);
    expect(catalogue.workflows.has(BUILD_GUIDELINE)).toBe(true);
  });

  // Spec: processes.md P-13: a Run made this version, so no Workflow that could propose it is named in its place.
  it("looks for no producer of an artifact a Run without a Workflow made", async () => {
    const guideline = { ...GUIDELINE, madeBy: { workflow: null, thread: "run-1" } };
    const reads: string[] = [];
    const reader = fixtureReader(reads, { guideline, roles: new Map() });
    const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, reader);
    expect(reads).toContain(GUIDELINE.reference);
    expect(reads).not.toContain(BUILD_GUIDELINE);
    expect(reads).not.toContain(null);
    expect(catalogue.declaredProducers.has(GUIDELINE_ITEM)).toBe(false);
  });

  it("reads at most MAXIMUM_PROCESS_READS items, the root and tools included", async () => {
    const width = 250;
    const root: WorkflowDefinition = {
      reference: "fixture-wide@1",
      name: "Fictional wide Workflow",
      description: "",
      exports: {},
      steps: Array.from({ length: width }, (_, index) => ({
        kind: "step",
        key: `s${String(index)}`,
        role: "main",
        step: `step-${String(index)}@1`,
        start: "automatic",
        inputBindings: {},
      })),
    };
    const toolStep = (index: number): ToolStepDefinition => ({
      kind: "tool",
      name: `Tool ${String(index)}`,
      description: "",
      tool: `tool-${String(index)}@1`,
      inputs: {},
      input_slots: {},
      parameters: {},
      propose: null,
      requirements: [],
      limits: null,
    });
    const reads: string[] = [];
    const reader: ProcessReader = {
      ...fixtureReader([]),
      readItem: (reference) => {
        reads.push(reference);
        if (reference === root.reference) {
          return Promise.resolve({ kind: "workflow", workflow: root });
        }
        const index = Number(/-(\d+)@/.exec(reference)?.[1]);
        return Promise.resolve(
          reference.startsWith("step-")
            ? { kind: "step", step: stepSummaryOf(reference, toolStep(index), null) }
            : { kind: "tool", tool: { reference, name: reference, outputs: {}, modelUse: "none" } },
        );
      },
    };

    const { catalogue } = await loadProcess(root.reference, reader);

    expect(reads.length).toBeLessThanOrEqual(MAXIMUM_PROCESS_READS);
    expect(catalogue.steps.size + catalogue.tools.size).toBeLessThan(MAXIMUM_PROCESS_READS);
  });

  it("fails when the reference is not a Workflow", async () => {
    await expect(loadProcess("step-annotate@1", fixtureReader([]))).rejects.toThrow("not a Workflow");
  });
});
