import { beforeEach, describe, expect, it, vi } from "vitest";
import { listChangeSets, readChangeSetEdits } from "../../../api/content/changeSetsApi";
import type { ChangeSetSummary } from "../../../api/content/reviewDecoders";
import { listSteps, listWorkflows, type WorkflowSummary } from "../../../api/content/workflowsApi";
import { loadPickerItems } from "./pickerItems";

vi.mock("../../../api/content/changeSetsApi", () => ({ listChangeSets: vi.fn(), readChangeSetEdits: vi.fn() }));
vi.mock("../../../api/content/workflowsApi", () => ({ listSteps: vi.fn(), listWorkflows: vi.fn() }));

// Fictional Workflows and change sets only.
function workflow(reference: string): WorkflowSummary {
  return {
    reference,
    name: reference,
    description: "",
    stepCount: 1,
    readsSourceVersion: false,
    runsInProject: true,
    abstract: false,
    lifecycle: { state: "active", reason: null, replacedBy: null },
    startsNewWork: true,
    inputs: [],
    purpose: null,
    library: null,
    fromBasis: false,
    partOf: [],
    kindClass: "",
    generalWorkflows: [],
    theme: null,
    searchText: reference,
  };
}

const OLD_CHANGE_SET = { changeSetId: "old-change-set", title: "An old change", openedBy: "ada" } as ChangeSetSummary;

beforeEach(() => {
  vi.mocked(listSteps).mockResolvedValue({ version: "latest", steps: [] });
  vi.mocked(listChangeSets).mockImplementation((_project, state) =>
    Promise.resolve(state === "open" ? [OLD_CHANGE_SET] : []),
  );
  vi.mocked(listWorkflows).mockImplementation((_project, commit) =>
    Promise.resolve({
      version: commit ?? "latest",
      // At an old change set's head its base still pins the library's retired Workflow (G2).
      workflows:
        commit === null
          ? [workflow("current@1")]
          : [workflow("current@1"), workflow("retired@1"), workflow("proposed@2")],
    } as unknown as Awaited<ReturnType<typeof listWorkflows>>),
  );
  vi.mocked(readChangeSetEdits).mockResolvedValue({ head: "old-head", edited: new Set(["proposed@2"]) });
});

describe("loadPickerItems", () => {
  // Spec: workflow-names WN-5, G2 of the Sol audit of 4 Nov: an open or sent-back change set adds
  // only its own proposed edits to the picker, never what its older base pins, such as a retired
  // library Workflow.
  it("adds only the change set's own edits, marked with it", async () => {
    const items = await loadPickerItems("fictional-project", "ada", new AbortController().signal);

    expect(items.workflows.map((item) => [item.reference, item.proposedIn?.changeSetId ?? null])).toEqual([
      ["current@1", null],
      ["proposed@2", "old-change-set"],
    ]);
  });
});
