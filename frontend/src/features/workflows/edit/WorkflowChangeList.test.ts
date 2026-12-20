import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { ItemNameContext, type ItemNameCache } from "../../items";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { contextEntries } from "../context/contextEntries";
import StepContextDetails from "../context/StepContextDetails";
import type { ContextSources } from "../context/loadContextSources";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import WorkflowChangeList from "./WorkflowChangeList";
import type { WorkflowChange } from "../model/workflowChanges";
import type { PlannedInput } from "../../../api/content/stepPlans";

const originalCatalogue = fixtureCatalogue();
const review = originalCatalogue.steps.get("step-review@1");
if (review === undefined) throw new Error("fixture has review step");
const catalogue = {
  ...originalCatalogue,
  steps: new Map(originalCatalogue.steps).set(review.reference, {
    ...review,
    definition: {
      ...review.definition,
      declared_inputs: [
        { name: "annotations", label: "Annotations to review", description: "", accepts: [], required: true },
      ],
      translations: {
        de: { name: "Review annotations", description: "", input_labels: { annotations: "Aussagen für das Review" } },
      },
    },
  }),
};
const workflow = fixtureWorkflow(ANNOTATE_AND_MODEL);
const before: WorkflowContent = {
  kind: "workflow",
  structure: { kind: "sequence" },
  name: "Fictional schema",
  description: "",
  derived_from: [],
  steps: workflow.steps.map((step) => {
    if (step.kind === "step")
      return {
        ...step,
        input_bindings: Object.fromEntries(
          Object.entries(step.inputBindings).map(([slot, from]) => [
            slot,
            { from_step: from.fromStep, part: from.part },
          ]),
        ),
      };
    // A sub-workflow use as stored, without wires or bound definitions (ADR-0043 D2, D3): the fixture has neither.
    if (step.kind === "workflow") return { kind: step.kind, key: step.key, role: step.role, workflow: step.workflow };
    throw new Error("the fixture places no abstract step");
  }),
  exports: {},
};
const names = { nameOf: () => Promise.resolve(null) } as unknown as ItemNameCache;
const show = (child: ReturnType<typeof createElement>) =>
  renderToStaticMarkup(
    withWorkspace(createElement(MemoryRouter, null, createElement(ItemNameContext.Provider, { value: names }, child))),
  );

// Spec: vocabulary review row 16, Johannes "as recommended": names come from the pinned
// step and its declared ports; an address must not stand in for either name.
it("names both steps and ports in a binding change instead of showing key.part", async () => {
  await i18n.changeLanguage("en");
  const text = show(
    createElement(WorkflowChangeList, {
      changes: [
        {
          kind: "bindingAdded",
          key: "review_annotations",
          slot: "annotations",
          from: { from_step: "annotate", part: "result" },
        },
      ],
      before,
      after: before,
      catalogue,
    }),
  ).replace(/<[^>]+>/g, "");
  expect(text).toContain("Review annotations");
  expect(text).toContain("Annotate");
  expect(text).toContain("Annotations to review");
  expect(text).toContain("Annotate, annotations");
  expect(text).not.toContain("review_annotations.annotations");
  expect(text).not.toContain("annotate.result");

  // Spec: the same decision applies to context reads, including the step producing the
  // value and the output label that the graph shows: with none declared, its type (graph wording sweep, 4 Nov).
  const loaded = {
    definitions: new Map([...catalogue.steps].map(([ref, step]) => [ref, step.definition])),
    sources: {
      artifacts: new Map(),
      namedItems: new Map(),
      itemReferences: new Map(),
      vocabularies: [],
      itemCounts: new Map(),
      keyOf: () => "",
      prompts: new Map(),
      tools: new Map(),
      dmwTools: new Map(),
      builtInTools: new Map(),
    },
  } satisfies ContextSources;
  for (const [key, expected, address] of [
    ["review_annotations", "from Annotate, annotations", "annotate.result"],
    ["annotate", "from Expand abbreviations, Text units", "prepare_subject.expanded"],
  ]) {
    const entry = contextEntries({ workflow, catalogue }, loaded).find((candidate) => candidate.nodeId === key);
    if (entry === undefined || entry.context === null) throw new Error("fixture has context");
    const { context, node, graph } = entry;
    const shown = show(createElement(StepContextDetails, { context, node, graph })).replace(/<[^>]+>/g, "");
    expect(shown).toContain(expected);
    expect(shown).not.toContain(address);
  }
});

// Spec: row 16 applies to every change kind. Removed values use the old graph, and
// defaults may address a loaded step inside a sub-schema.
const changeExamples: readonly [WorkflowChange, string][] = [
  [
    { kind: "stepAdded", key: "review_annotations", use: { kind: "step", reference: "step-review@1" }, role: "main" },
    "Review annotations",
  ],
  [
    {
      kind: "stepAdded",
      key: "prepare_subject",
      use: { kind: "workflow", reference: "workflow-prepare-subject@1" },
      role: "input",
    },
    "Prepare the subject",
  ],
  [{ kind: "stepRemoved", key: "review_annotations" }, "Review annotations"],
  [{ kind: "stepMoved", key: "review_annotations" }, "Review annotations moved"],
  [{ kind: "roleChanged", key: "review_annotations", before: "main", after: "input" }, "Review annotations step role:"],
  [
    { kind: "startChanged", key: "review_annotations", before: "automatic", after: "on_request" },
    "Review annotations start:",
  ],
  [
    {
      kind: "bindingRemoved",
      key: "review_annotations",
      slot: "annotations",
      from: { from_step: "annotate", part: "result" },
    },
    "Review annotations, Annotations to review ← Annotate, annotations",
  ],
  [
    {
      kind: "bindingChanged",
      key: "review_annotations",
      slot: "annotations",
      before: { from_step: "annotate", part: "result" },
      after: { from_step: "propose", part: "result" },
    },
    "Annotate, annotations → Propose model change, change set",
  ],
  [
    { kind: "exportAdded", name: "Findings", from: { from_step: "annotate", part: "result" } },
    "result Findings ← Annotate, annotations",
  ],
  [
    { kind: "exportRemoved", name: "Findings", from: { from_step: "annotate", part: "result" } },
    "result Findings ← Annotate, annotations",
  ],
  [
    {
      kind: "exportChanged",
      name: "Findings",
      before: { from_step: "annotate", part: "result" },
      after: { from_step: "propose", part: "result" },
    },
    "Annotate, annotations → Propose model change, change set",
  ],
  [
    { kind: "defaultAdded", destination: "review_annotations.annotations", value: "fictional" },
    "default Review annotations, Annotations to review = fictional",
  ],
  [
    { kind: "defaultRemoved", destination: "review_annotations.annotations", value: "fictional" },
    "default Review annotations, Annotations to review = fictional",
  ],
  [
    { kind: "defaultChanged", destination: "review_annotations.annotations", before: "old", after: "new" },
    "default Review annotations, Annotations to review: old → new",
  ],
  [
    { kind: "defaultAdded", destination: "prepare_subject.expand.units", value: "fictional" },
    "default Expand abbreviations, units = fictional",
  ],
];
it.each(changeExamples)("uses names for $kind", async (change, expected) => {
  await i18n.changeLanguage("en");
  const after =
    change.kind === "stepRemoved"
      ? { ...before, steps: before.steps.filter((step) => step.key !== change.key) }
      : before;
  const text = show(createElement(WorkflowChangeList, { changes: [change], before, after, catalogue })).replace(
    /<[^>]+>/g,
    "",
  );
  expect(text).toContain(expected);
  expect(text).not.toContain("review_annotations");
  expect(text).not.toContain("prepare_subject.expand");
});

it("shows both pinned item names and versions when the step is repinned", async () => {
  await i18n.changeLanguage("en");
  const after = {
    ...before,
    steps: before.steps.map((step) => (step.key === "review_annotations" ? { ...step, step: "step-review@2" } : step)),
  };
  const updated = {
    ...catalogue,
    steps: new Map(catalogue.steps).set("step-review@2", {
      ...review,
      reference: "step-review@2",
      name: "Review the findings",
    }),
  };
  const text = show(
    createElement(WorkflowChangeList, {
      changes: [{ kind: "stepRepinned", key: "review_annotations", before: "step-review@1", after: "step-review@2" }],
      before,
      after,
      catalogue: updated,
    }),
  ).replace(/<[^>]+>/g, "");
  expect(text).toContain("Review annotations @1 → Review the findings @2");
  expect(text).not.toContain("review_annotations");
});

// Spec: the walk of 14 Dec: a start input reads by the label B plans for it, not by its type.
it("names a start input by its planned label", async () => {
  await i18n.changeLanguage("de");
  const planned = new Map([["review_annotations.annotations", { label: "Frage" } as unknown as PlannedInput]]);
  const text = show(
    createElement(WorkflowChangeList, {
      changes: [{ kind: "startInputAdded", destination: "review_annotations.annotations" }],
      before,
      after: before,
      catalogue,
      planned,
    }),
  ).replace(/<[^>]+>/g, "");
  expect(text).toContain("beim Start abgefragt: Review annotations, Frage");
  await i18n.changeLanguage("en");
});
