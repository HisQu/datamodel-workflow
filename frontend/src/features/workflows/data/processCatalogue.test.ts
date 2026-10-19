import { describe, expect, it } from "vitest";
import type { ListedItem, ProcessItem } from "../../../api/content/processItemsApi";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  GUIDELINE,
  GUIDELINE_ITEM,
  PREPARE_SUBJECT,
  STEPS,
  WORKFLOWS,
} from "../model/processFixtures";
import { loadProcess, type ProcessReader } from "./processCatalogue";

function fixtureReader(reads: string[]): ProcessReader {
  const items = new Map<string, ProcessItem>([
    ...WORKFLOWS.map((workflow) => [workflow.reference, { kind: "workflow", workflow }] as const),
    ...STEPS.map((step) => [step.reference, { kind: "step", step }] as const),
    [GUIDELINE.reference, { kind: "artifact", artifact: GUIDELINE }],
  ]);
  return {
    readItem: (reference) => {
      reads.push(reference);
      return Promise.resolve(items.get(reference) ?? { kind: "other", reference });
    },
    findLatestItems: (itemIds) =>
      Promise.resolve(new Map<string, ListedItem>([...itemIds].filter((id) => id === GUIDELINE_ITEM).map((id) => [id, { kind: "artifact", reference: GUIDELINE.reference }]))),
  };
}

describe("loadProcess", () => {
  it("reads the Workflow, its steps and sub-workflows, the artifacts its steps read and the Workflows that made them", async () => {
    const reads: string[] = [];
    const { workflow, catalogue } = await loadProcess(ANNOTATE_AND_MODEL, fixtureReader(reads));
    expect(workflow.reference).toBe(ANNOTATE_AND_MODEL);
    expect([...catalogue.workflows.keys()].sort()).toEqual([ANNOTATE_AND_MODEL, BUILD_GUIDELINE, PREPARE_SUBJECT].sort());
    expect(catalogue.steps.has("step-render@1")).toBe(true);
    // The floating guideline read is known by its item ID; the label list is not an artifact.
    expect([...catalogue.artifacts.keys()]).toEqual([GUIDELINE_ITEM]);
    expect(new Set(reads).size).toBe(reads.length);
  });

  it("fails when the reference is not a Workflow", async () => {
    await expect(loadProcess("step-annotate@1", fixtureReader([]))).rejects.toThrow("not a Workflow");
  });
});
