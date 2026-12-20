import { describe, expect, it } from "vitest";
import type { StepUse, WorkflowDefinition } from "../../../api/content/processDefinitions";
import i18n from "../../../i18n";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph, type GraphNode, type GraphPort } from "../model/workflowGraph";
import { cardDetails } from "./detailLines";
import { nodeText, portFacts, portStart, portWords } from "./nodeText";

/*
 * Spec: Johannes, 4 Nov 15:13: "Would be nice if that llm slop is removed like kein embedding modell", and the
 * graph wording sweep of that day (findings 1 to 4), and his 15:15 question on the start form's inputs. Fictional
 * fixture Workflows only.
 */
const german = i18n.getFixedT("de");
const english = i18n.getFixedT("en");
const shown = fixtureWorkflow(ANNOTATE_AND_MODEL);
const graph = workflowGraph(shown, fixtureCatalogue(), new Set());
const node = (id: string): GraphNode => {
  const found = graph.nodes.find((candidate) => candidate.id === id);
  if (found === undefined) throw new Error(`the fixture has ${id}`);
  return found;
};
const portOf = (of: GraphNode, direction: GraphPort["direction"], name: string): GraphPort => {
  const found = of.ports.find((candidate) => candidate.direction === direction && candidate.name === name);
  if (found === undefined) throw new Error(`${of.id} has ${direction} ${name}`);
  return found;
};
const details = (of: GraphNode) =>
  cardDetails(
    of,
    { catalogue: fixtureCatalogue(), numberOf: () => null, previousStep: null, promptSections: null, axes: null },
    german,
  );

describe("a tool step's card (sweep 1, 4)", () => {
  it("states no generated tool fact: no built-in name, no embedding words", () => {
    const words = nodeText(node("check"), null, german);
    expect(words.fact).toBeNull();
    expect(words.label).not.toContain("run_checks");
    expect(words.label).not.toMatch(/Embedding/u);
    // names no built-in tool and no model use in the card's details.
    {
      const text = details(node("check"))
        .flatMap((line) => line.values.map((value) => value.text))
        .join(" ");
      expect(text).not.toContain("run_checks");
      expect(text).not.toMatch(/Embedding/u);
    }
  });
});

describe("a port's name (sweep 2)", () => {
  it("shows an output without a declared label by its translated type alone, never its slot id", () => {
    const words = portWords(node("check"), portOf(node("check"), "output", "report"), german);
    expect(words.type).toBeNull();
    expect(words.purpose).not.toBe("report");
    expect(words.purpose).toBe(
      portWords(node("check"), { ...portOf(node("check"), "output", "report"), name: "result" }, german).purpose,
    );
    // shows an input without a declared label by its type alone, never its slot id.
    {
      const words = portWords(node("check"), portOf(node("check"), "input", "change_set"), german);
      expect(words).toEqual({ purpose: words.purpose, type: null });
      expect(words.purpose).not.toMatch(/change.set/u);
    }
  });

  // Sol round 1 (S1): a step's outputs of one type must stay apart ("Read the pinned ontology files" gives modules,
  // pins and report, all Text); until its interface declares labels, each keeps its own name beside the type.
  it("keeps two outputs of one type apart", () => {
    const check = node("check");
    const report = portOf(check, "output", "report");
    const text = { ...report, kinds: ["text" as const] };
    const twins: GraphNode = {
      ...check,
      ports: [
        ...check.ports.filter((port) => port.direction === "input"),
        { ...text, id: "out:modules", name: "modules" },
        { ...text, id: "out:pins", name: "pins" },
      ],
    };
    const [modules, pins] = twins.ports
      .filter((port) => port.direction === "output")
      .map((port) => portWords(twins, port, german));
    expect(modules?.purpose).not.toBe(pins?.purpose);
    expect(modules?.type).toBe("Text");
  });
});

describe("an unreadable step (sweep 3)", () => {
  it("is named as unavailable, without its key or reference", () => {
    const ghostStep: StepUse = {
      kind: "step",
      key: "ghost_step",
      role: "main",
      step: "step-missing@1",
      start: "automatic",
      inputBindings: {},
    };
    const ghostly = { ...shown, steps: [...shown.steps, ghostStep] };
    const ghost = workflowGraph(ghostly, fixtureCatalogue(), new Set()).nodes.find(
      (candidate) => candidate.id === "ghost_step",
    );
    if (ghost === undefined) throw new Error("the ghost step is drawn");
    const words = nodeText(ghost, null, german);
    expect(words.title).toBe("Schritt nicht verfügbar");
    expect(words.fact).toBeNull();
    expect(words.label).not.toContain("ghost_step");
    expect(words.label).not.toContain("step-missing@1");
  });
});

describe("an input the start form fills (Johannes, 15:15)", () => {
  const unbound = {
    ...shown,
    steps: shown.steps.map((use) =>
      use.kind === "step" && use.key === "propose" ? { ...use, inputBindings: {} } : use,
    ),
  };
  const declared = { ...unbound, startInputs: ["propose.annotations"] };
  const propose = (workflow: WorkflowDefinition) => {
    const found = workflowGraph(workflow, fixtureCatalogue(), new Set()).nodes.find(
      (candidate) => candidate.id === "propose",
    );
    if (found === undefined) throw new Error("propose is drawn");
    return found;
  };

  it("says Start, and that the start form fills it, keeping its need", () => {
    const port = portOf(propose(declared), "input", "annotations");
    expect(port).toMatchObject({ connected: false, filledBy: "workflow_input" });
    expect(portStart(port, english)).toBe("Start");
    expect(portFacts(port, english)).toContain("from the start form");
    expect(portFacts(port, german)).toContain("aus dem Startformular");
    expect(portFacts(port, english)).toContain(port.need === "required" ? "Required" : "Optional");
    // says nothing of the start form for an input it doesn't fill.
    {
      const port = portOf(propose(unbound), "input", "annotations");
      expect(portStart(port, english)).toBeNull();
      expect(portFacts(port, english)).not.toContain("start form");
    }
  });

  // Sol round 1 (S3), as module B's input_fills: a wire fills its slot before a declared destination does.
  it("doesn't mark a wired input as Start, even where its destination is declared", () => {
    const wired = { ...shown, startInputs: ["propose.annotations"] };
    const port = portOf(propose(wired), "input", "annotations");
    expect(port.connected).toBe(true);
    expect(portStart(port, english)).toBeNull();
  });

  // The sweep's finding 13 acceptance: a default-only input is not labelled Start; module B's check, where the editor
  // has one, says what fills an input before the declaration does.
  it("doesn't mark an input a default fills as Start", () => {
    const filled = workflowGraph(declared, fixtureCatalogue(), new Set(), {
      allOutputs: false,
      inputFills: new Map([["propose", { annotations: "default" as const }]]),
    });
    const port = filled.nodes
      .find((candidate) => candidate.id === "propose")
      ?.ports.find((candidate) => candidate.direction === "input" && candidate.name === "annotations");
    expect(port?.filledBy).toBe("default");
    expect(port === undefined ? "missing port" : portStart(port, english)).toBeNull();
  });
});
