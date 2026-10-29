import { expect, it } from "vitest";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import { processTerm } from "../../../api/content/processTerms";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { matchesSearch, recentWorkflowItems, searchWords, workflowGroups } from "./workflowGroups";

/** Lists without themes title none. */
const NO_THEMES = (theme: string) => theme;
const workflow = (id: string, facts: Partial<WorkflowSummary> = {}): WorkflowSummary => ({
  reference: `${id}@1`, name: id, description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, inputs: [], outputTypes: [], purpose: null,
  library: null, fromBasis: false, partOf: [], kindClass: processTerm("Workflow"), kindOf: null, theme: null, ...facts,
});

it("groups by what the listing says a Workflow is, a starred one only under favourites (F97)", () => {
  const listed = [
    workflow("modelling", { fromBasis: true }),
    workflow("prepare", { fromBasis: true, partOf: [{ reference: "modelling@1", name: "modelling" }] }),
    workflow("render", { library: "fictional-library" }),
    workflow("own"),
    workflow("guideline", { fromBasis: true }),
    workflow("unnamed-basis", { fromBasis: true, runsInProject: false }),
  ];
  const groups = workflowGroups(listed, new Set(["guideline"]), [], NO_THEMES).map((group) => [group.name, group.workflows.map((item) => item.name), group.folded, group.marksOrigin]);
  expect(groups).toEqual([
    ["favourites", ["guideline"], false, true],
    ["project", ["render", "own"], false, false],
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
    workflow("places", { kindOf: general }),
    workflow("review-memories", { fromBasis: true, kindClass: memories }),
    workflow("persons", { kindOf: { ...general, reference: "annotate@2" } }),
    workflow("modelling", { fromBasis: true }),
    workflow("edit", { fromBasis: true, kindClass: processTerm("EditItemWorkflow"), kindOf: general }),
  ];
  const groups = workflowGroups(listed, new Set(), [], NO_THEMES).map((group) => [group.name, group.kind?.key ?? null, group.workflows.map((item) => item.name)]);
  expect(groups).toEqual([
    ["project", null, ["annotate"]],
    // One general Workflow is one kind, whichever of its versions a kind pins.
    ["project", "item:annotate", ["places", "persons"]],
    ["basis", null, ["modelling"]],
    ["basis", `class:${memories}`, ["review-memories"]],
    // The general Workflow is the nearer kind than a purpose's class.
    ["basis", "item:annotate", ["edit"]],
  ]);
  // A kind the project runs comes before one it doesn't, as its Workflows do.
  const offered = [workflow("rare", { kindClass: memories, runsInProject: false }), workflow("places", { kindOf: general })];
  expect(workflowGroups(offered, new Set(), [], NO_THEMES).map((group) => group.kind?.key)).toEqual(["item:annotate", `class:${memories}`]);
});

it("offers the three Workflows started most recently, by item, a starred one among the favourites only (F123)", () => {
  const listed = ["a", "b", "c", "d", "e"].map((id) => workflow(id));
  const groups = workflowGroups(listed, new Set(["b"]), ["e", "b", "d", "a", "c"], NO_THEMES).map((group) => [group.name, group.workflows.map((item) => item.name)]);
  expect(groups).toEqual([
    ["favourites", ["b"]],
    ["recent", ["e", "d", "a"]],
    ["project", ["c"]],
  ]);
});

it("reads the recent Workflows from the Threads started from them, newest first, each item once", () => {
  const thread = (workflowRef: string | null, parent: string | null, createdAt: string) => ({ workflow: workflowRef, parent, createdAt }) as unknown as ThreadSummary;
  expect(recentWorkflowItems([
    thread("a@1", null, "2026-10-29T08:00:00Z"),
    thread("b@1", null, "2026-10-29T09:00:00Z"),
    thread("a@2", null, "2026-10-29T10:00:00Z"),
    thread(null, null, "2026-10-29T11:00:00Z"),
    thread("c@1", "t#3", "2026-10-29T12:00:00Z"),
  ])).toEqual(["a", "b"]);
});

it("finds a Workflow by every word, in its name, description or inputs", () => {
  const annotate = workflow("annotate", { description: "Mark the persons", inputs: [{ label: "Subject", accepts: [], required: true }] });
  expect(matchesSearch(annotate, searchWords("SUBJECT persons"))).toBe(true);
  expect(matchesSearch(annotate, searchWords("subject places"))).toBe(false);
  expect(matchesSearch(annotate, searchWords("  "))).toBe(true);
});

it("splits each origin by the work area its Workflows serve, the areas by name, before the kinds (P-20, F123)", () => {
  const area = (name: string) => `https://w3id.org/hisqu/dmw/process#${name}`;
  const words: Record<string, string> = { [area("CorpusWork")]: "Korpus", [area("OntologyWork")]: "Ontologie", [area("MemoryWork")]: "Erinnerungen" };
  const listed = [
    workflow("modelling", { fromBasis: true, theme: area("OntologyWork") }),
    workflow("ingest", { fromBasis: true, theme: area("CorpusWork") }),
    workflow("keep", { fromBasis: true, theme: area("MemoryWork"), kindClass: processTerm("KeepMemoryWorkflow") }),
    workflow("shapes", { fromBasis: true, theme: area("OntologyWork") }),
    workflow("own"),
    workflow("places", { kindOf: { reference: "annotate@1", name: "Annotate entities" } }),
  ];
  const groups = workflowGroups(listed, new Set(), [], (theme) => words[theme] ?? theme).map((group) => [group.name, group.kind?.key ?? null, group.workflows.map((item) => item.name)]);
  expect(groups).toEqual([
    ["project", null, ["own"]],
    ["project", "item:annotate", ["places"]],
    // A theme says what a Workflow is for, ahead of the class its purpose gives it.
    ["basis", `theme:${area("MemoryWork")}`, ["keep"]],
    ["basis", `theme:${area("CorpusWork")}`, ["ingest"]],
    ["basis", `theme:${area("OntologyWork")}`, ["modelling", "shapes"]],
  ]);
});
