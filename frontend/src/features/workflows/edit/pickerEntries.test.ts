import { describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import type { DataKind, ListedStep, WorkflowSummary } from "../../../api/content/workflowsApi";
import { pickerGroups, searchPicker } from "./pickerEntries";
import type { PickerItems } from "./pickerItems";

const english = i18n.getFixedT("en");

function step(name: string, library: string | null, input: DataKind, output: DataKind): ListedStep {
  return {
    reference: `${name.toLowerCase().replaceAll(" ", "-")}@1`,
    name,
    description: "",
    stepKind: "agent",
    library,
    inputs: [{ name: "subject", kinds: [input], required: true, defaultValue: null, label: "Subject", description: "", segmentType: null, itemKind: null }],
    outputs: [{ name: "result", kind: output }],
  };
}

const workflow = (reference: string, name: string): WorkflowSummary => ({ reference, name, description: "", stepCount: 2, readsSourceVersion: false, runsInProject: true, outputKinds: [] });

// Fictional: one own step, two from a pinned library, one proposed, and two Workflows.
const ITEMS: PickerItems = {
  steps: [
    { ...step("Review claims", "fictional-library", "annotations", "annotations"), proposedIn: null },
    { ...step("Expand abbreviations", null, "text", "text_units"), proposedIn: null },
    { ...step("Annotate entries", "fictional-library", "text_units", "annotations"), proposedIn: null },
    { ...step("Expand abbreviations", null, "text", "text_units"), reference: "expand-abbreviations@2", proposedIn: { changeSetId: "cs-1", title: "Better expansion" } },
  ],
  workflows: [
    { ...workflow("self@3", "The edited Workflow"), proposedIn: null },
    { ...workflow("other@1", "Prepare the subject"), proposedIn: null },
  ],
};

describe("the step picker's entries", () => {
  it("lists the project's own steps, then each pinned library's, then other Workflows, never the edited one", () => {
    const groups = pickerGroups(ITEMS, "self");
    expect(groups.map((group) => group.source)).toEqual([{ kind: "own" }, { kind: "library", projectId: "fictional-library" }, { kind: "workflows" }]);
    expect(groups[0]?.entries.map((entry) => [entry.item.name, entry.proposedIn?.title ?? null])).toEqual([
      ["Expand abbreviations", null],
      ["Expand abbreviations", "Better expansion"],
    ]);
    expect(groups[2]?.entries.map((entry) => entry.item.name)).toEqual(["Prepare the subject"]);
  });

  it("finds a step by a type it takes or gives, in words", () => {
    const found = searchPicker(pickerGroups(ITEMS, "self"), "text units", english);
    expect(found.flatMap((group) => group.entries.map((entry) => entry.item.reference))).toEqual(["expand-abbreviations@1", "expand-abbreviations@2", "annotate-entries@1"]);
  });
});
