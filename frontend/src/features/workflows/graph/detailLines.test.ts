import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph, type StepGraphNode } from "../model/workflowGraph";
import { cardDetails, type DetailLine } from "./detailLines";

// Spec: Johannes, 3 Dec 11:07, on the import Workflow's step card: "weird that i can'T see which tools we use, or have
// any access to tools and skills that are fed to the process etc." A step card names every tool its step may call:
// a built-in tool in words (no internal name, P-F), a project tool by a link to its item.

function stepNode(predicate: (node: StepGraphNode) => boolean): StepGraphNode {
  const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set());
  const found = graph.nodes.find((node): node is StepGraphNode => node.kind === "step" && predicate(node));
  if (found === undefined) throw new Error("the fixture Workflow has that step");
  return found;
}

const TITLES = new Map([["read_source_text", "Read a document"]]);

function linesOf(node: StepGraphNode): DetailLine[] {
  return cardDetails(
    node,
    {
      catalogue: { ...fixtureCatalogue(), dmwToolTitles: TITLES },
      numberOf: () => null,
      previousStep: null,
      promptSections: null,
      axes: null,
    },
    i18n.t,
  );
}

const lineOf = (node: StepGraphNode, key: DetailLine["key"]) => linesOf(node).find((line) => line.key === key);

it.each([
  ["en", "DMW: run the checks"],
  ["de", "DMW: Prüfungen ausführen"],
])("names a built-in tool in words on a tool step's card (%s)", async (language, shown) => {
  await i18n.changeLanguage(language);
  const tool = lineOf(
    stepNode((node) => node.step?.definition.kind === "tool"),
    "tool",
  );
  expect(tool?.values.map((value) => value.text)).toEqual([shown]);
  expect(tool?.values[0]?.link).toBeUndefined();
});

it("lists an agent step's skills, then DMW's tools by name, project tools and skill servers", async () => {
  await i18n.changeLanguage("en");
  const original = stepNode((node) => node.step?.definition.kind === "agent");
  if (original.step?.definition.kind !== "agent") throw new Error("an agent step");
  const definition = {
    ...original.step.definition,
    skills: [{ skill: "0192f0e2-cccc-7000-8000-000000000002@c0ffee9", use: "offered" as const }],
    tools: {
      dmw: ["read_source_text"],
      item_tools: ["0192f0e2-cccc-7000-8000-000000000001@c0ffee9"],
      skill_servers: ["fictional-search"],
    },
  };
  const node = { ...original, step: { ...original.step, definition } };
  const values = lineOf(node, "mayCall")?.values ?? [];
  expect(values.map((value) => value.item ?? value.text)).toEqual([
    "Read a document",
    "0192f0e2-cccc-7000-8000-000000000001@c0ffee9",
    "fictional-search",
  ]);
  // What opens comes first: the largest shipped step calls 21 tools, and the card scrolls (T-16).
  const keys = linesOf(node).map((line) => line.key);
  expect(keys.indexOf("skills")).toBe(keys.indexOf("mayCall") - 1);
});
