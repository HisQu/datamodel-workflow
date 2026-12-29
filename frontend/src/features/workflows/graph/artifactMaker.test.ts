// @vitest-environment happy-dom
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeAll, expect, it } from "vitest";
import type { ArtifactSummary } from "../../../api/content/processDefinitions";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  fixtureCatalogue,
  fixtureWorkflow,
  GUIDELINE,
  GUIDELINE_ITEM,
} from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import { cardDetails } from "./detailLines";
import { GraphActionsContext } from "./graphActions";
import { NodeControls } from "./NodeControls";

const WORKFLOW = { text: "Build the annotation guideline", link: `/workflows/${BUILD_GUIDELINE}` };

function guideline(madeBy: ArtifactSummary["madeBy"], declared: boolean) {
  const catalogue = fixtureCatalogue({
    artifacts: new Map([[GUIDELINE_ITEM, { ...GUIDELINE, madeBy }]]),
    declaredProducers: new Map(declared ? [[GUIDELINE_ITEM, BUILD_GUIDELINE]] : []),
  });
  const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set());
  const node = graph.nodes.find((candidate) => candidate.kind === "artifact");
  if (node === undefined) throw new Error("the fixture Workflow reads the guideline");
  return { node, catalogue };
}

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

// Spec: processes.md P-13: under "Made by" the open card links what made the version, the Workflow or just the Run,
// each said once; that a Workflow can build the artifact is a statement of its own and names no maker.
it.each<[string, ArtifactSummary["madeBy"], boolean, object[], object[] | undefined]>([
  ["a run of a Workflow", { workflow: BUILD_GUIDELINE, thread: "run-1" }, false, [WORKFLOW], undefined],
  ["a Run alone", { workflow: null, thread: "run-1" }, true, [{ text: "Run", link: "/threads/run-1" }], undefined],
  ["nothing recorded, but a Workflow can build it", null, true, [{ text: "Made by hand" }], [WORKFLOW]],
  ["nothing recorded", null, false, [{ text: "Made by hand" }], undefined],
])("lists on the open card what made an artifact: %s", (_maker, madeBy, declared, made, canBeBuilt) => {
  const { node, catalogue } = guideline(madeBy, declared);
  const context = { catalogue, numberOf: () => null, previousStep: null, promptSections: null, axes: null };
  const lines = new Map(cardDetails(node, context, i18n.t).map((line) => [line.key, line.values]));
  expect(lines.get("madeBy")).toEqual(made);
  expect(lines.get("canBeBuiltBy")).toEqual(canBeBuilt);
});

// Spec: P-B (actions, not dead displays): the Run that made an artifact is one link away, with or without a Workflow.
it.each<[string, ArtifactSummary["madeBy"], string[]]>([
  ["the Run alone", { workflow: null, thread: "run-1" }, ["/threads/run-1"]],
  ["nothing", null, []],
])("offers %s beside an artifact in the list", (_links, madeBy, links) => {
  const { node } = guideline(madeBy, false);
  const actions = { toggle: () => undefined, toggleCard: () => undefined, edit: null, stepLinkInThread: null };
  const controls = createElement(NodeControls, { node, title: "Guideline" });
  const page = createElement(GraphActionsContext.Provider, { value: actions }, controls);
  const shown = document.createElement("div");
  shown.innerHTML = renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null, page)));
  expect([...shown.querySelectorAll("a")].map((link) => link.getAttribute("href"))).toEqual(links);
});
