import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { WorkflowDefinition } from "../../../api/content/processDefinitions";
import i18n from "../../../i18n";
import { ItemNameContext, type ItemNameCache } from "../../items";
import { fixtureCatalogue } from "../model/processFixtures";
import WorkflowChangeList from "./WorkflowChangeList";

const SKELETON = "0192f0e2-cccc-7000-8000-000000000007@s1";
const skeleton: WorkflowDefinition = {
  reference: SKELETON,
  name: "Fictional skeleton",
  description: "",
  steps: [
    {
      kind: "abstract",
      key: "produce",
      role: "main",
      start: "automatic",
      accepts: [],
      required: true,
      label: "Produce the draft",
      description: "",
      inputBindings: {},
    },
  ],
  exports: {},
};
const catalogue = fixtureCatalogue({ workflows: new Map([...fixtureCatalogue().workflows, [SKELETON, skeleton]]) });
const content = (definition: string): WorkflowContent => ({
  kind: "workflow",
  structure: { kind: "sequence" },
  name: "Fictional schema",
  description: "",
  derived_from: [],
  exports: {},
  steps: [{ key: "develop", role: "main", workflow: SKELETON, definitions: { produce: { definition } } }],
});
const names = { nameOf: () => Promise.resolve(null) } as unknown as ItemNameCache;
const shown = (catalogueShown = catalogue) =>
  renderToStaticMarkup(
    withWorkspace(
      createElement(
        MemoryRouter,
        null,
        createElement(
          ItemNameContext.Provider,
          { value: names },
          createElement(WorkflowChangeList, {
            changes: [
              {
                kind: "definitionBound",
                key: "develop",
                abstractStep: "produce",
                before: "step-a@1",
                after: "step-b@1",
              },
            ],
            before: content("step-a@1"),
            after: content("step-b@1"),
            catalogue: catalogueShown,
          }),
        ),
      ),
    ),
  );

// Spec: vocabulary review row 16 and the orchestrator's item 4 of 3 Nov: a binding change names the abstract step by
// its label where the nested process schema is at hand; only where it isn't does its key show, kept technical.
it("names the abstract step a binding changes by its label", async () => {
  await i18n.changeLanguage("en");
  const html = shown();
  expect(html).toContain("Produce the draft");
  expect(html).not.toContain("<code>produce</code>");
  // keeps the abstract step's key technical where the nested process schema is not at hand.
  await i18n.changeLanguage("en");
  expect(shown(fixtureCatalogue())).toContain("<code>produce</code>");
});
