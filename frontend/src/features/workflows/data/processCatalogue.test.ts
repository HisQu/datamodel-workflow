import { describe, expect, it } from "vitest";
import type { ListedItem, ProcessItem } from "../../../api/content/processItemsApi";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  CORPUS_DESCRIPTION,
  CORPUS_ITEM,
  GUIDELINE,
  GUIDELINE_ITEM,
  LABEL_LIST,
  LABEL_LIST_ITEM,
  PREPARE_SUBJECT,
  STEPS,
  WORKFLOWS,
} from "../model/processFixtures";
import { loadProcess, type ProcessReader } from "./processCatalogue";

interface FixtureOptions {
  readonly guideline?: typeof GUIDELINE;
  readonly roles?: ReadonlyMap<string, string>;
}

function fixtureReader(reads: string[], { guideline = GUIDELINE, roles = new Map([["corpus_description", CORPUS_ITEM], ["label_list", LABEL_LIST_ITEM]]) }: FixtureOptions = {}): ProcessReader {
  const items = new Map<string, ProcessItem>([
    ...WORKFLOWS.map((workflow) => [workflow.reference, { kind: "workflow", workflow }] as const),
    ...STEPS.map((step) => [step.reference, { kind: "step", step }] as const),
    [guideline.reference, { kind: "artifact", artifact: guideline }],
    [CORPUS_DESCRIPTION.reference, { kind: "artifact", artifact: CORPUS_DESCRIPTION }],
  ]);
  const listing = new Map<string, ListedItem>([
    [GUIDELINE_ITEM, { kind: "artifact", reference: guideline.reference, name: guideline.name }],
    [CORPUS_ITEM, { kind: "artifact", reference: CORPUS_DESCRIPTION.reference, name: CORPUS_DESCRIPTION.name }],
    [LABEL_LIST_ITEM, { kind: "label_list", reference: LABEL_LIST.reference, name: LABEL_LIST.name }],
  ]);
  return {
    readItem: (reference) => {
      reads.push(reference);
      return Promise.resolve(items.get(reference) ?? { kind: "other", item: { reference, name: reference, kind: "other" } });
    },
    findLatestItems: (itemIds) => Promise.resolve(new Map([...listing].filter(([id]) => itemIds.has(id)))),
    findRoleBindings: () => Promise.resolve(roles),
    listWorkflows: () => Promise.resolve(WORKFLOWS.map((workflow) => workflow.reference)),
  };
}

describe("loadProcess", () => {
  it("reads the Workflow, its steps and sub-workflows, the artifacts its steps read and the Workflows that made them", async () => {
    const reads: string[] = [];
    const { workflow, catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader(reads));
    expect(workflow.reference).toBe(ANNOTATE_AND_MODEL);
    expect([...catalogue.workflows.keys()].sort()).toEqual([ANNOTATE_AND_MODEL, BUILD_GUIDELINE, PREPARE_SUBJECT].sort());
    expect(catalogue.steps.has("step-render@1")).toBe(true);
    expect(catalogue.artifacts.get(GUIDELINE_ITEM)).toEqual(GUIDELINE);
    expect(new Set(reads).size).toBe(reads.length);
  });

  it("resolves roles through the project's bindings, and knows non-artifacts from the listing alone", async () => {
    const reads: string[] = [];
    const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader(reads));
    expect(catalogue.artifacts.get("role:corpus_description")).toEqual(CORPUS_DESCRIPTION);
    expect(catalogue.namedItems.get("role:label_list")).toEqual(LABEL_LIST);
    expect(reads).not.toContain(LABEL_LIST.reference);
  });

  it("leaves a role the project does not bind unresolved", async () => {
    const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader([], { roles: new Map() }));
    expect(catalogue.artifacts.has("role:corpus_description")).toBe(false);
    expect(catalogue.namedItems.has("role:label_list")).toBe(false);
  });

  it("finds the Workflow that proposes an artifact made by hand", async () => {
    const byHand = { ...GUIDELINE, madeBy: null };
    const { catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader([], { guideline: byHand }));
    expect([...catalogue.declaredProducers]).toEqual([[GUIDELINE_ITEM, BUILD_GUIDELINE]]);
    expect(catalogue.workflows.has(BUILD_GUIDELINE)).toBe(true);
  });

  it("fails when the reference is not a Workflow", async () => {
    await expect(loadProcess("step-annotate@1", fixtureReader([]))).rejects.toThrow("not a Workflow");
  });
});
