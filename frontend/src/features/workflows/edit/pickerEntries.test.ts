import { describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import { literalType, processTerm } from "../../../api/content/processTerms";
import type { DataTypeRef, ListedStep, WorkflowSummary } from "../../../api/content/workflowsApi";
import { pickerGroups, pickerPortTypes, searchPicker } from "./pickerEntries";
import type { PickerItems } from "./pickerItems";

const english = i18n.getFixedT("en");

const type = (iri: string, many = false): DataTypeRef => ({ type: iri, many, segmentType: null, holds: [] });
const TEXT = type(literalType("string"));
const TEXT_UNITS = type(processTerm("TextUnit"), true);
const ANNOTATIONS = type(processTerm("Annotation"), true);

function step(name: string, library: string | null, input: DataTypeRef, output: DataTypeRef): ListedStep {
  return {
    reference: `${name.toLowerCase().replaceAll(" ", "-")}@1`,
    name,
    description: "",
    searchText: name,
    stepKind: "agent",
    library,
    fromBasis: false,
    inputs: [
      { name: "subject", accepts: [input], required: true, defaultValue: null, label: "Subject", description: "" },
    ],
    outputs: [{ name: "result", produces: [output] }],
  };
}

const workflow = (reference: string, name: string): WorkflowSummary => ({
  reference,
  name,
  description: "",
  stepCount: 2,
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
  kindClass: processTerm("Workflow"),
  generalWorkflows: [],
  theme: null,
  searchText: "",
});

// Fictional: one own step, two from a pinned library, one proposed, and two Workflows.
const ITEMS: PickerItems = {
  steps: [
    { ...step("Review claims", "fictional-library", ANNOTATIONS, ANNOTATIONS), proposedIn: null },
    { ...step("Expand abbreviations", null, TEXT, TEXT_UNITS), proposedIn: null },
    { ...step("Annotate entries", "fictional-library", TEXT_UNITS, ANNOTATIONS), proposedIn: null },
    {
      ...step("Expand abbreviations", null, TEXT, TEXT_UNITS),
      reference: "expand-abbreviations@2",
      proposedIn: { changeSetId: "cs-1", title: "Better expansion" },
    },
  ],
  workflows: [
    { ...workflow("self@3", "The edited Workflow"), proposedIn: null },
    { ...workflow("other@1", "Prepare the subject"), proposedIn: null },
  ],
};

describe("the step picker's entries", () => {
  // Spec: RL-2 / P-21: changing display language preserves source-word and port searches.
  it("finds a German step by either language and by the types it takes or gives", () => {
    const german = {
      ...step("Abkürzungen auflösen", null, TEXT, TEXT_UNITS),
      searchText: "Expand abbreviations\nAbkürzungen auflösen",
      proposedIn: null,
    };
    const groups = pickerGroups({ steps: [german], workflows: [] }, "self");
    for (const query of ["expand", "Abkürzungen", "text unit"]) {
      expect(
        searchPicker(groups, query, english).flatMap((group) => group.entries.map((entry) => entry.item.name)),
      ).toEqual(["Abkürzungen auflösen"]);
    }
    // finds a step by a type it takes or gives, in words.
    {
      const found = searchPicker(pickerGroups(ITEMS, "self"), "text unit", english);
      expect(found.flatMap((group) => group.entries.map((entry) => entry.item.reference))).toEqual([
        "expand-abbreviations@1",
        "expand-abbreviations@2",
        "annotate-entries@1",
      ]);
    }
    // Spec: P-21 (Sol German names S5): a Workflow is found by what module B says it is found by, in every language it has,
    // so its own English words find it while it is shown in German.
    // finds a Workflow shown in German by its own words.
    {
      const german = {
        ...workflow("prepare@1", "Den Eintrag vorbereiten"),
        searchText: ["Den Eintrag vorbereiten", "Prepare the entry"].join(" "),
        proposedIn: null,
      };
      const groups = pickerGroups({ steps: [], workflows: [german] }, "self");
      expect(
        searchPicker(groups, "prepare the entry", english).flatMap((group) =>
          group.entries.map((entry) => entry.item.name),
        ),
      ).toEqual(["Den Eintrag vorbereiten"]);
    }
  });

  it("lists the project's own steps, then each pinned library's, then other Workflows, never the edited one", () => {
    const groups = pickerGroups(ITEMS, "self");
    expect(groups.map((group) => group.source)).toEqual([
      { kind: "own" },
      { kind: "library", projectId: "fictional-library", fromBasis: false },
      { kind: "workflows" },
    ]);
    expect(groups[0]?.entries.map((entry) => [entry.item.name, entry.proposedIn?.title ?? null])).toEqual([
      ["Expand abbreviations", null],
      ["Expand abbreviations", "Better expansion"],
    ]);
    expect(groups[2]?.entries.map((entry) => entry.item.name)).toEqual(["Prepare the subject"]);
  });

  // Spec: #192 (tester, 14 Nov): "Add step" filters by the type a step takes and the type it gives, apart from each
  // other, where the text search matches both directions at once.
  it("filters the steps by the type they take and the type they give, each on its own side", () => {
    const groups = pickerGroups(ITEMS, "self");
    const references = (types: { takes: string | null; gives: string | null }) =>
      searchPicker(groups, "", english, types).flatMap((group) => group.entries.map((entry) => entry.item.reference));
    expect(references({ takes: TEXT_UNITS.type, gives: null })).toEqual(["annotate-entries@1"]);
    expect(references({ takes: null, gives: TEXT_UNITS.type })).toEqual([
      "expand-abbreviations@1",
      "expand-abbreviations@2",
    ]);
    expect(references({ takes: ANNOTATIONS.type, gives: ANNOTATIONS.type })).toEqual(["review-claims@1"]);
    expect(
      pickerPortTypes(groups, "takes", english)
        .map((offered) => offered.iri)
        .sort(),
    ).toEqual([TEXT.type, TEXT_UNITS.type, ANNOTATIONS.type].sort());
  });
});
