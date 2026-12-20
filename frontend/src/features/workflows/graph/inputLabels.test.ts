import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { ItemNameContext, type ItemNameCache } from "../../items";
import { contextEntries } from "../context/contextEntries";
import type { ContextSources } from "../context/loadContextSources";
import StepContextDetails from "../context/StepContextDetails";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import { portWords } from "./nodeText";

const original = fixtureCatalogue();
const review = original.steps.get("step-review@1");
if (review === undefined) throw new Error("fixture has review step");
const catalogue = {
  ...original,
  steps: new Map(original.steps).set(review.reference, {
    ...review,
    definition: {
      ...review.definition,
      declared_inputs: [
        { name: "annotations", label: "Annotations to review", description: "", accepts: [], required: true },
      ],
      translations: {
        de: { name: "Annotationen prüfen", description: "", input_labels: { annotations: "Annotationen im Review" } },
      },
    },
  }),
};
const bound = fixtureWorkflow(ANNOTATE_AND_MODEL);
/** The same process schema with the review step's input left unbound. */
const unbound = {
  ...bound,
  steps: bound.steps.map((step) =>
    step.kind === "step" && step.key === "review_annotations" ? { ...step, inputBindings: {} } : step,
  ),
};
const sources = {
  definitions: new Map([...catalogue.steps].map(([reference, step]) => [reference, step.definition])),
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
const names = { nameOf: () => Promise.resolve(null) } as unknown as ItemNameCache;

// Spec: vocabulary review row 16, decided 3 Nov "as recommended": an input is named by its declared label in the
// reader's language, never by its key, wherever it shows: bound or unbound in a step's context, and on the graph card.
it.each([
  ["en", "Annotations to review"],
  ["de", "Annotationen im Review"],
])("names a step's input by its declared label, bound or not (%s)", async (language, label) => {
  await i18n.changeLanguage(language);
  for (const workflow of [bound, unbound]) {
    const entry = contextEntries({ workflow, catalogue }, sources).find(
      (candidate) => candidate.nodeId === "review_annotations",
    );
    if (entry === undefined || entry.context === null) throw new Error("fixture has context");
    const text = renderToStaticMarkup(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(
            ItemNameContext.Provider,
            { value: names },
            createElement(StepContextDetails, { context: entry.context, node: entry.node, graph: entry.graph }),
          ),
        ),
      ),
    ).replace(/<[^>]+>/g, " ");
    expect(text).toContain(label);
  }
  const node = workflowGraph(bound, catalogue, new Set()).nodes.find(
    (candidate) => candidate.id === "review_annotations",
  );
  const port = node?.ports.find((candidate) => candidate.direction === "input" && candidate.name === "annotations");
  if (node === undefined || port === undefined) throw new Error("fixture has the input port");
  expect(portWords(node, port, i18n.getFixedT(language)).purpose).toBe(label);
  await i18n.changeLanguage("en");
});
