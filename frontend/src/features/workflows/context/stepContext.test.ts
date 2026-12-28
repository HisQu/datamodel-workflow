import { describe, expect, it } from "vitest";
import type { CatalogueDmwTool } from "../../../api/content/authoring/stepCatalogueApi";
import type { AgentStepDefinition, ToolStepDefinition } from "../../../api/content/authoring/stepDecoders";
import { REFERENCE_VOCABULARIES_SCHEMA } from "../../../api/content/contextSourcesApi";
import { newStepDefinition } from "../../processAuthoring/steps/stepDefinitions";
import { selectorKey } from "./loadContextSources";
import { promptSections, stepContext, type StepContextSources } from "./stepContext";

/** Fictional: a modelling step like the library's, over a made-up corpus and taxonomy. */
const PROMPT = "fictional-prompt@1";
const TOOL = "fictional-matcher@1";
const DESCRIPTOR_ROLE = "role:reference_vocabularies";
const PROMPT_TEXT = [
  "Model one entry.",
  "",
  "## The corpus",
  "",
  "{corpus}",
  "",
  "## Similar examples",
  "",
  "{examples}",
  "",
  "## Questions",
  "",
  "{questions}",
  "",
  "## Candidates",
  "",
  "{candidates}",
].join("\n");

const dmwTool = (name: string, resource: CatalogueDmwTool["resource"], writes = false): CatalogueDmwTool => ({
  name,
  title: name,
  description: "",
  submits: null,
  resource,
  writes,
});

const SOURCES: StepContextSources = {
  artifacts: new Map([
    ["role:corpus_description", { name: "Corpus description", facts: { bytes: 4000, schema: "markdown" } }],
    [DESCRIPTOR_ROLE, { name: "Reference vocabularies", facts: { bytes: 900, schema: REFERENCE_VOCABULARIES_SCHEMA } }],
  ]),
  namedItems: new Map(),
  itemReferences: new Map(),
  vocabularies: [{ name: "Fictional taxonomy", version: "taxonomy@1", terms: 950, triples: 6400, problem: null }],
  itemCounts: new Map([
    ["few_shot_example", 5],
    ["competency_question", 6],
  ]),
  keyOf: selectorKey,
  prompts: new Map([[PROMPT, PROMPT_TEXT]]),
  tools: new Map([
    [
      TOOL,
      {
        name: "match_terms",
        runtime: "python",
        modelUse: "none",
        model: null,
        limits: { timeoutSeconds: 120, memoryMegabytes: 512, outputMegabytes: 1 },
      },
    ],
  ]),
  dmwTools: new Map(
    [
      dmwTool("search_reference_vocabularies", "reference_vocabularies"),
      dmwTool("propose_change_set", "change_sets", true),
      dmwTool("list_skills", "skills"),
      dmwTool("read_skill", "skills"),
    ].map((tool) => [tool.name, tool]),
  ),
  builtInTools: new Map(),
};

function modellingStep(): AgentStepDefinition {
  const step = newStepDefinition("agent", "Propose the model change");
  if (step.kind !== "agent") {
    throw new Error("expected an agent step");
  }
  return {
    ...step,
    prompt: PROMPT,
    placeholders: {
      corpus: { source: "selector", selector: { kind: "item", version: 1, item: { role: "corpus_description" } } },
      examples: {
        source: "selector",
        selector: {
          kind: "few_shot_examples",
          version: 1,
          examples: { source: "ranking", input: "similar" },
          maximum_examples: 3,
          include_notes: true,
        },
      },
      questions: {
        source: "selector",
        selector: { kind: "competency_questions", version: 1, tags: [], include_sparql: false },
      },
      candidates: { source: "input", input: "candidates" },
    },
    skills: [{ skill: "fictional-skill@1", use: "requested" }],
    tools: { dmw: ["search_reference_vocabularies", "propose_change_set"], item_tools: [], skill_servers: [] },
    output: { kind: "change_set", required: true, allowed_item_kinds: ["ontology_module"] },
    session: { mode: "thread" },
    context_compaction: {
      method: "fit_to_budget",
      version: 1,
      parameters: { maximum_input_tokens: 60000, reduce_in_order: ["examples", "questions"] },
    },
  };
}

describe("stepContext", () => {
  it("says how each placeholder reaches an agent, what compaction reduces first, and which tools read on demand", () => {
    const context = stepContext(
      modellingStep(),
      { candidates: { fromStep: "find_term_candidates", part: "candidates" } },
      SOURCES,
    );
    const agent = context.agent;
    if (agent === null) {
      throw new Error("expected an agent context");
    }

    expect(context.reads.map((read) => [read.via, read.resource, read.access])).toEqual([
      ["corpus", "artifact", "whole"],
      ["examples", "examples", "selection"],
      ["questions", "model", "whole"],
      ["candidates", "earlier_step", "step_input"],
      ["session", "thread_history", "session"],
      ["search_reference_vocabularies", "reference_vocabularies", "search"],
      ["list_skills", "skills", "search"],
      ["read_skill", "skills", "search"],
    ]);
    const examples = context.reads.find((read) => read.via === "examples");
    expect(examples?.limits).toContainEqual({ key: "maximum_examples", value: 3 });
    expect(examples?.size).toEqual({ items: 5, bytes: null, terms: null });
    expect(context.reads.find((read) => read.via === "candidates")?.from).toEqual({
      fromStep: "find_term_candidates",
      part: "candidates",
    });
    expect(agent.placeholders.map((placeholder) => [placeholder.name, placeholder.reducedAt])).toEqual([
      ["corpus", null],
      ["examples", 1],
      ["questions", 2],
      ["candidates", null],
    ]);
    expect(agent.compaction.maximumInputTokens).toBe(60000);
    expect(agent.tools.map((tool) => [tool.name, tool.grant, tool.writes])).toEqual([
      ["search_reference_vocabularies", "declared", false],
      ["propose_change_set", "declared", true],
      ["list_skills", "skills", false],
      ["read_skill", "skills", false],
    ]);
    // The prompt's own text and the corpus description read whole (4000 bytes ≈ 1000 tokens).
    expect(agent.knownTokens).toBe(agent.promptTokens + 1000);
    expect(context.writes.map((write) => [write.resource, write.via])).toEqual([
      ["change_sets", "output"],
      ["change_sets", "propose_change_set"],
    ]);
  });

  it("names the reference vocabularies a tool step reads by reference beside their descriptor, and the tool's limits", () => {
    const blank = newStepDefinition("tool", "Find term candidates");
    if (blank.kind !== "tool") {
      throw new Error("expected a tool step");
    }
    const step: ToolStepDefinition = {
      ...blank,
      tool: TOOL,
      inputs: {
        references: {
          source: "selector",
          selector: { kind: "item", version: 1, item: { role: "reference_vocabularies" } },
        },
        vocabularies: { source: "selector", selector: { kind: "reference_vocabularies", version: 1 } },
      },
      limits: { timeout_seconds: 60, memory_megabytes: null, output_megabytes: null },
    };

    const context = stepContext(step, {}, SOURCES);

    expect(context.reads.map((read) => [read.resource, read.access, read.name])).toEqual([
      ["artifact", "whole", "Reference vocabularies"],
      ["artifact", "whole", "Fictional taxonomy"],
    ]);
    expect(context.reads[1]?.size).toEqual({ items: null, bytes: null, terms: 950 });
    expect(context.tool).toMatchObject({
      tool: "match_terms",
      builtIn: false,
      modelUse: "none",
      runtime: "python",
      limits: { timeoutSeconds: 60, memoryMegabytes: 512, outputMegabytes: 1 },
    });
  });
});

describe("promptSections", () => {
  it("splits at headings and counts each section's own text without its placeholders", () => {
    const sections = promptSections(PROMPT_TEXT);
    expect(sections.map((section) => [section.heading, section.placeholders])).toEqual([
      [null, []],
      ["The corpus", ["corpus"]],
      ["Similar examples", ["examples"]],
      ["Questions", ["questions"]],
      ["Candidates", ["candidates"]],
    ]);
    expect(sections[1]?.characters).toBe("## The corpus\n\n\n".length);
  });
});
