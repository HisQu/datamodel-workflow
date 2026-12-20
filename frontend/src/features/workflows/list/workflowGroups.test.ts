import { expect, it } from "vitest";
import { processTerm } from "../../../api/content/processTerms";
import { matchesSearch, searchWords, workflowGroups } from "./workflowGroups";
import { listedWorkflow as workflow } from "./workflowListFixtures";

/** Lists without themes title none. */
const NO_THEMES = (theme: string) => theme;

it("groups by what the listing says a Workflow is, a starred one only under favourites (F97)", () => {
  const listed = [
    workflow("modelling", { fromBasis: true }),
    workflow("prepare", { fromBasis: true, partOf: [{ reference: "modelling@1", name: "modelling" }] }),
    workflow("render", { library: "fictional-library" }),
    workflow("own"),
    workflow("guideline", { fromBasis: true }),
    workflow("unnamed-basis", { fromBasis: true, runsInProject: false }),
  ];
  const groups = workflowGroups(listed, new Set(["guideline"]), [], NO_THEMES).map((group) => [
    group.name,
    group.workflows.map((item) => item.name),
    group.folded,
    group.marksOrigin,
  ]);
  expect(groups).toEqual([
    ["favourites", ["guideline"], false, true],
    ["project", ["own"], false, false],
    // A pinned library's is not the project's own (F63): its own group, each row naming its library.
    ["library", ["render"], false, true],
    // Those the project runs come first.
    ["basis", ["modelling", "unnamed-basis"], false, false],
    // Favourites and parts mark where each comes from, as their heading doesn't.
    ["parts", ["prepare"], true, true],
  ]);
  expect(workflowGroups([workflow("own")], new Set(), [], NO_THEMES).map((group) => group.name)).toEqual(["project"]);
});

it("splits the project's Workflows and the DMW basis by kind, each after its own group (P-19)", () => {
  const general = { reference: "annotate@1", name: "Annotate entities" };
  const memories = processTerm("ReviewMemoriesWorkflow");
  const listed = [
    workflow("annotate"),
    workflow("places", { generalWorkflows: [general] }),
    workflow("review-memories", { fromBasis: true, kindClass: memories }),
    workflow("persons", { generalWorkflows: [{ ...general, reference: "annotate@2" }] }),
    workflow("modelling", { fromBasis: true }),
    workflow("edit", { fromBasis: true, kindClass: processTerm("EditItemWorkflow"), generalWorkflows: [general] }),
  ];
  const groups = workflowGroups(listed, new Set(), [], NO_THEMES).map((group) => [
    group.name,
    group.kind?.key ?? null,
    group.workflows.map((item) => item.name),
  ]);
  expect(groups).toEqual([
    ["project", null, ["annotate"]],
    // One general Workflow is one kind, whichever of its versions a kind pins.
    ["project", "item:annotate", ["places", "persons"]],
    ["basis", null, ["modelling"]],
    ["basis", `class:${memories}`, ["review-memories"]],
    // The general Workflow is the nearer kind than a purpose's class.
    ["basis", "item:annotate", ["edit"]],
  ]);
  // #251: a kind is a category, folded until opened; the origin's own group stays open.
  expect(workflowGroups(listed, new Set(), [], NO_THEMES).map((group) => group.folded)).toEqual([
    false,
    true,
    false,
    true,
    true,
  ]);
  // A kind the project runs comes before one it doesn't, as its Workflows do.
  const offered = [
    workflow("rare", { kindClass: memories, runsInProject: false }),
    workflow("places", { generalWorkflows: [general] }),
  ];
  expect(workflowGroups(offered, new Set(), [], NO_THEMES).map((group) => group.kind?.key)).toEqual([
    "item:annotate",
    `class:${memories}`,
  ]);
});

it("puts a kind of a kind under the most general Workflow it is a kind of (P-19, ADR-0038)", () => {
  const annotate = { reference: "annotate@1", name: "Annotate entities" };
  const places = { reference: "places@1", name: "Annotate places" };
  const listed = [
    workflow("places", { generalWorkflows: [annotate] }),
    workflow("charter-places", { generalWorkflows: [places, annotate] }),
  ];
  const groups = workflowGroups(listed, new Set(), [], NO_THEMES).map((group) => [
    group.kind?.key ?? null,
    group.workflows.map((item) => item.name),
  ]);
  expect(groups).toEqual([["item:annotate", ["places", "charter-places"]]]);
});

it("offers the three Workflows started most recently, by item, a starred one among the favourites only (F123)", () => {
  const listed = ["a", "b", "c", "d", "e"].map((id) => workflow(id));
  const groups = workflowGroups(listed, new Set(["b"]), ["e", "b", "d", "a", "c"], NO_THEMES).map((group) => [
    group.name,
    group.workflows.map((item) => item.name),
  ]);
  expect(groups).toEqual([
    ["favourites", ["b"]],
    ["recent", ["e", "d", "a"]],
    ["project", ["c"]],
  ]);
});

it("finds a Workflow by every word of what the server says it is found by, in any language (P-21)", () => {
  // What the server says it is found by: its name and description in every language it has, and its inputs' labels.
  const annotate = workflow("annotate", {
    searchText: ["annotate", "Annotieren", "Mark the persons", "Subject"].join("\n"),
  });
  expect(matchesSearch(annotate, searchWords("SUBJECT persons"))).toBe(true);
  expect(matchesSearch(annotate, searchWords("annotieren"))).toBe(true);
  expect(matchesSearch(annotate, searchWords("subject places"))).toBe(false);
  expect(matchesSearch(annotate, searchWords("  "))).toBe(true);
});

it("splits each origin by the work area its Workflows serve, the areas by name, before the kinds (P-20, F123)", () => {
  const area = (name: string) => `https://w3id.org/hisqu/dmw/process#${name}`;
  const words: Record<string, string> = {
    [area("CorpusWork")]: "Korpus",
    [area("OntologyWork")]: "Ontologie",
    [area("MemoryWork")]: "Erinnerungen",
  };
  const listed = [
    workflow("modelling", { fromBasis: true, theme: area("OntologyWork") }),
    workflow("ingest", { fromBasis: true, theme: area("CorpusWork") }),
    workflow("keep", { fromBasis: true, theme: area("MemoryWork"), kindClass: processTerm("KeepMemoryWorkflow") }),
    workflow("shapes", { fromBasis: true, theme: area("OntologyWork") }),
    workflow("own"),
    workflow("places", { generalWorkflows: [{ reference: "annotate@1", name: "Annotate entities" }] }),
  ];
  const groups = workflowGroups(listed, new Set(), [], (theme) => words[theme] ?? theme).map((group) => [
    group.name,
    group.kind?.key ?? null,
    group.workflows.map((item) => item.name),
  ]);
  expect(groups).toEqual([
    ["project", null, ["own"]],
    ["project", "item:annotate", ["places"]],
    // A theme says what a Workflow is for, ahead of the class its purpose gives it.
    ["basis", `theme:${area("MemoryWork")}`, ["keep"]],
    ["basis", `theme:${area("CorpusWork")}`, ["ingest"]],
    ["basis", `theme:${area("OntologyWork")}`, ["modelling", "shapes"]],
  ]);
});
