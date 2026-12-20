import type { TFunction } from "i18next";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import type { Selector } from "../../../api/content/authoring/selectorDecoders";
import type { HumanStepDefinition } from "../../../api/content/authoring/stepDecoders";
import { decodeProcessItem } from "../../../api/content/processItemsApi";
import { readObject } from "../../../api/http/jsonDecoding";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph, type GraphPort, type SelectionGraphNode } from "../model/workflowGraph";
import { nodeText, portFacts, portType, portWords, propertyName } from "./nodeText";
import { cardDetails } from "./detailLines";

/** Returns the key and its values, so a test sees which words were chosen. */
const t = ((key: string, values?: Record<string, unknown>) =>
  values === undefined ? key : `${key}${JSON.stringify(values)}`) as unknown as TFunction;

type Questions = Extract<Selector, { kind: "competency_questions" }>;

function questions(reads: readonly Questions[]): SelectionGraphNode {
  const [first] = reads;
  if (first === undefined) {
    throw new Error("a selection has a read");
  }
  return {
    id: "selection:competency_questions:",
    parentId: null,
    band: "input",
    depth: 0,
    ports: [],
    kind: "selection",
    version: null,
    selector: first,
    reads,
    item: null,
    count: 4,
    expandable: false,
    expanded: false,
  };
}

const withSparql: Questions = { kind: "competency_questions", version: 1, tags: [], include_sparql: true };
const withoutSparql: Questions = { ...withSparql, include_sparql: false };

describe("nodeText", () => {
  it.each([true, false])("shows shipped person-step display instructions, translated %s", (translated) => {
    // Spec: T1C-R3-01 / P-21: the open card reads display instructions, with source fallback.
    const seed: unknown = JSON.parse(
      readFileSync(
        new URL("../../../../../server/seed/library/items/steps/check-the-findings.json", import.meta.url),
        "utf8",
      ),
    );
    const definition = readObject(seed, "seeded step");
    const german = readObject(readObject(definition["translations"], "translations")["de"], "German");
    const decoded = decodeProcessItem({
      reference: "fictional-step@1234",
      kind: "step",
      name: german["name"],
      instructions: translated ? german["instructions"] : null,
      definition: { kind: "step", definition },
    });
    if (decoded.kind !== "step") throw new Error("fixture decodes as a step");
    const catalogue = fixtureCatalogue();
    const original = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set()).nodes.find(
      (node) => node.kind === "step",
    );
    if (original?.kind !== "step") throw new Error("fixture has a step");
    const node = { ...original, step: decoded.step };
    const asks = cardDetails(
      node,
      { catalogue, numberOf: () => null, previousStep: null, promptSections: null, axes: null },
      i18n.getFixedT("de"),
    ).find((line) => line.key === "asks")?.values[0]?.text;
    expect(asks).toContain(translated ? "Sehen Sie sich Anzahlen" : "Look at the counts");
    if (translated) expect(asks).not.toContain("Look at the counts");
  });

  it.each([false, true])("shows German graph and open-card choices, partial map %s", (partial) => {
    // Spec: T1C-R2-01 / P-21: both Workflow response facts read the same display map.
    const catalogue = fixtureCatalogue();
    const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set());
    const original = graph.nodes.find((node) => node.kind === "step" && node.step !== null);
    if (original?.kind !== "step" || original.step === null) throw new Error("fixture has a step");
    const options = [...(partial ? [{ key: "constructor", label: "Create" }] : []), { key: "done", label: "Done" }];
    const definition: HumanStepDefinition = {
      kind: "human",
      name: "Finish",
      description: "",
      instructions: "",
      inputs: {},
      response: { kind: "choice", options },
    };
    // The real item decoder must retain the source label for an absent translation,
    // including a valid key named constructor (the narrow review's reachable witness).
    const decoded = decodeProcessItem({
      reference: original.reference,
      kind: "step",
      name: "Abschließen",
      choice_labels: { done: "Fertig" },
      definition: { kind: "step", definition },
    });
    if (decoded.kind !== "step") throw new Error("fixture decodes as a step");
    const node = { ...original, step: decoded.step };
    const german = i18n.getFixedT("de");
    const fact = nodeText(node, null, german).fact;
    const details = cardDetails(
      node,
      { catalogue, numberOf: () => null, previousStep: null, promptSections: null, axes: null },
      german,
    ).find((line) => line.key === "answer")?.values[0]?.text;
    expect(fact).toContain("Fertig");
    expect(details).toContain("Fertig");
    expect(fact).not.toContain("Done");
    expect(details).not.toContain("Done");
    if (partial) {
      expect(fact).toContain("Create, Fertig");
      expect(details).toContain("Create, Fertig");
    }
    expect(decoded.step.definition).toMatchObject({ response: { kind: "choice", options } });
  });

  it.each([
    { axes: { needsPerson: true, usesLlm: true }, words: ["workflows.axes.needsPerson", "workflows.axes.withLlm"] },
    {
      axes: { needsPerson: false, usesLlm: false },
      words: ["workflows.axes.inputsCovered", "workflows.axes.withoutLlm"],
    },
    // A tool that doesn't resolve: no LLM word, never a guessed "without".
    { axes: { needsPerson: false, usesLlm: null }, words: ["workflows.axes.inputsCovered"] },
    // Without a plan, as in the editor's draft: no line at all.
    { axes: null, words: null },
  ])("names both of a step's axes on its open card, as the plan says them: $words", ({ axes, words }) => {
    // Spec: WD-1+3 (Johannes, 30 Oct 11:35): a person's input or covered inputs; with or without an LLM.
    const catalogue = fixtureCatalogue();
    const node = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set()).nodes.find(
      (candidate) => candidate.kind === "step" && candidate.step !== null,
    );
    if (node === undefined) throw new Error("fixture has a step");
    const kind = cardDetails(
      node,
      { catalogue, numberOf: () => null, previousStep: null, promptSections: null, axes },
      t,
    ).find((line) => line.key === "kind");
    expect(kind?.values.map((value) => value.text) ?? null).toEqual(words);
  });

  // Spec: the orchestrator's UI wording brief, item 3 (acceptance-runs W2, "Skill 1" by design): the open card
  // names each skill an agent step uses by the skill's own name, as its page does; P-F, no numbered stand-in.
  it("names each skill of an agent step by the skill item, never by its place in the list", () => {
    const catalogue = fixtureCatalogue();
    const original = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set()).nodes.find(
      (candidate) => candidate.kind === "step" && candidate.step?.definition.kind === "agent",
    );
    if (original?.kind !== "step" || original.step?.definition.kind !== "agent")
      throw new Error("fixture has an agent step");
    const skills = [
      { skill: "fictional-lookup@1", use: "offered" as const },
      { skill: "fictional-cite@2", use: "requested" as const },
    ];
    const node = { ...original, step: { ...original.step, definition: { ...original.step.definition, skills } } };
    const values =
      cardDetails(
        node,
        { catalogue, numberOf: () => null, previousStep: null, promptSections: null, axes: null },
        i18n.getFixedT("en"),
      ).find((line) => line.key === "skills")?.values ?? [];
    expect(values).toMatchObject([{ item: "fictional-lookup@1" }, { item: "fictional-cite@2" }]);
    expect(values.map((value) => value.text).join(" ")).not.toMatch(/Skill \d/);
  });

  it("names a source's read setting when every step that reads it shares it", () => {
    expect(nodeText(questions([withoutSparql, withoutSparql]), null, t).fact).toBe(
      'workflows.node.facts.questions{"count":4}, workflows.node.facts.withoutSparql',
    );
    // leaves out a setting the steps that read a source do not share.
    expect(nodeText(questions([withSparql, withoutSparql]), null, t).fact).toBe(
      'workflows.node.facts.questions{"count":4}',
    );
  });

  it("words a source as an input card (F61): its type in the DMW process ontology, then its version and origin", () => {
    const english = i18n.getFixedT("en");
    const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set());
    const words = (id: string) => {
      const node = graph.nodes.find((candidate) => candidate.id === id);
      if (node === undefined) throw new Error(`the fixture has ${id}`);
      const { kind, fact } = nodeText(node, null, english);
      return { kind, fact };
    };
    expect(words("artifact:role:corpus_description")).toEqual({
      kind: "Artifact",
      fact: "Version 1.0.0 · Made by hand",
    });
    expect(words("selection:label_list:role:label_list")).toEqual({
      kind: "Label list",
      fact: "Version 2.1.0 · 14 labels, with guidelines, examples that match the document or segment",
    });
  });

  // Spec: W-22 P7, audit C2-02: a screen reader hears the Run's state as module C shows it, in the one word map.
  it("announces a step's state on the run graph with C's word: a person's wait as Input", () => {
    const step = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set()).nodes.find(
      (node) => node.kind === "step",
    );
    if (step === undefined) throw new Error("the fixture has a step");
    expect(nodeText(step, "input", t).label).toContain('workflows.node.state{"state":"threads.stepStates.input"}');
    expect(nodeText(step, null, t).label).not.toContain("workflows.node.state");
  });

  it("writes an annotation property's name out", () => {
    expect(propertyName("http://example.invalid/petitions#triggerPhrase")).toBe("trigger phrase");
    expect(propertyName("http://www.w3.org/2004/02/skos/core#editorialNote")).toBe("editorial note");
  });
});

describe("port words (F40)", () => {
  const english = i18n.getFixedT("en");
  const port = (overrides: Partial<GraphPort>): GraphPort => ({
    id: "in:claims",
    direction: "input",
    name: "candidate_claims",
    side: "left",
    kinds: ["annotations"],
    need: "required",
    connected: true,
    filledBy: null,
    reads: null,
    bindable: true,
    ...overrides,
  });
  const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set());
  const step = graph.nodes.find((node) => node.kind === "step");
  if (step === undefined) {
    throw new Error("the fixture has a step");
  }

  // The graph wording sweep, 4 Nov (finding 2): a port with no declared label shows its type alone, not its slot id.
  it("shows a port without a declared label by its type, a union as one choice, and never a guessed type", () => {
    expect(portWords(step, port({}), english)).toEqual({ purpose: "Annotations", type: null });
    expect(portType(port({ kinds: ["text", "annotations"] }), english)).toBe("Text or Annotations");
    expect(portType(port({ kinds: [] }), english)).toBe("Type not declared");
  });

  it("says whether the step needs an input, and never calls an output required or optional", () => {
    expect(portFacts(port({}), english)).toBe("Required");
    expect(portFacts(port({ need: "optional", connected: false, filledBy: "missing" }), english)).toBe(
      "Optional; nothing fills it",
    );
    expect(portFacts(port({ direction: "output", need: null, connected: false }), english)).toBe(
      "no later step uses it",
    );
  });

  // Spec: F102 CP-04: whether something fills an input is module B's to say, not the edges': a
  // Workflow input, a default or the fork point fills it with no edge drawn.
  // Johannes, 4 Nov 15:15: a Workflow input says the start form fills it, so it no longer reads as unused.
  it.each([
    ["workflow_input", "Required; from the start form"],
    ["default", "Required"],
    ["fork_point", "Required"],
    ["missing", "Required; nothing fills it"],
  ] as const)("reads an unbound input B says %s fills as %s", (fill, facts) => {
    const shown = fixtureWorkflow(ANNOTATE_AND_MODEL);
    const unbound = {
      ...shown,
      steps: shown.steps.map((use) =>
        use.kind === "step" && use.key === "propose" ? { ...use, inputBindings: {} } : use,
      ),
    };
    const edited = workflowGraph(unbound, fixtureCatalogue(), new Set(), {
      allOutputs: true,
      inputFills: new Map([["propose", { annotations: fill }]]),
    });
    const input = edited.nodes
      .find((node) => node.id === "propose")
      ?.ports.find((candidate) => candidate.name === "annotations");
    expect(input).toMatchObject({ connected: false });
    expect(input === undefined ? null : portFacts(input, english)).toBe(facts);
  });

  it("reads requiredness from the step's declared input slots", () => {
    const inputs = graph.nodes.flatMap((node) =>
      node.ports.filter((candidate) => candidate.direction === "input" && candidate.bindable),
    );
    expect(inputs.length).toBeGreaterThan(0);
    expect(inputs.every((input) => input.need === "required" || input.need === "optional")).toBe(true);
    expect(inputs.some((input) => input.need === "optional")).toBe(true);
  });
});
