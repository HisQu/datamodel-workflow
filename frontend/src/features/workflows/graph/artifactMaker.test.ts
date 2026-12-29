// @vitest-environment happy-dom
import { createElement, type ReactElement } from "react";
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
import CardDetails from "./CardDetails";
import { GraphActionsContext } from "./graphActions";
import { NodeControls } from "./NodeControls";

const SCHEMA = `Build the annotation guideline → /workflows/${BUILD_GUIDELINE}`;
const RUN = "Open the Run that made Annotation guideline → /threads/run-1";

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

function render(page: ReactElement): HTMLElement {
  const shown = document.createElement("div");
  shown.innerHTML = renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null, page)));
  return shown;
}
/** Each link as a screen reader names it, and where it goes. */
const links = (shown: Element) =>
  [...shown.querySelectorAll("a")].map(
    (link) => `${link.getAttribute("aria-label") ?? link.textContent} → ${link.getAttribute("href") ?? ""}`,
  );

// Spec: processes.md P-13: the open card links what made the version, the Workflow and the Run, each once, under
// "Made by"; that a Workflow can build the artifact is a statement of its own and names no maker.
it.each<[string, ArtifactSummary["madeBy"], boolean, string[], string[]]>([
  ["a run of a Workflow", { workflow: BUILD_GUIDELINE, thread: "run-1" }, false, ["Made by"], [SCHEMA, RUN]],
  ["a Run alone", { workflow: null, thread: "run-1" }, true, ["Made by"], [RUN]],
  ["nothing recorded, but a Workflow can build it", null, true, ["Made by", "Can be built by"], [SCHEMA]],
  ["nothing recorded", null, false, ["Made by"], []],
])("says on the open card what made an artifact: %s", (_maker, madeBy, declared, terms, linked) => {
  const { node, catalogue } = guideline(madeBy, declared);
  const context = { catalogue, numberOf: () => null, previousStep: null, axes: null };
  const card = render(createElement(CardDetails, { node, context, style: {} }));
  expect([...card.querySelectorAll("dt")].map((term) => term.textContent)).toEqual([...terms, "Version"]);
  expect(links(card)).toEqual(linked);
  expect(card.querySelector("dd")?.textContent === "Made by hand").toBe(madeBy === null);
});

// Spec: P-B (actions, not dead displays): the Run that made an artifact is one link away, with or without a Workflow.
it.each<[string, ArtifactSummary["madeBy"], string[]]>([
  ["the Run alone", { workflow: null, thread: "run-1" }, [RUN]],
  ["nothing", null, []],
])("offers %s beside an artifact in the list", (_links, madeBy, linked) => {
  const { node } = guideline(madeBy, false);
  const actions = { toggle: () => undefined, toggleCard: () => undefined, edit: null, stepLinkInThread: null };
  const controls = createElement(NodeControls, { node, title: GUIDELINE.name });
  expect(links(render(createElement(GraphActionsContext.Provider, { value: actions }, controls)))).toEqual(linked);
});
