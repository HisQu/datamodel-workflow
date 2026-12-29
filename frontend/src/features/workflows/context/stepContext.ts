import type { BuiltInTool, CatalogueDmwTool, ModelUse } from "../../../api/content/authoring/stepCatalogueApi";
import type {
  AgentStepDefinition,
  StepDefinition,
  ToolStepDefinition,
} from "../../../api/content/authoring/stepDecoders";
import type { ToolRuntimeFacts } from "../../../api/content/contextSourcesApi";
import type { OutputPartReference } from "../../../api/content/processDefinitions";
import { placeholderNames } from "../../processAuthoring/steps/stepDefinitions";
import { sourceAccess, type ReadSources, type ResourceAccess, type ResourceKind } from "./resourceAccess";

/**
 * What one step reads, writes and puts into an agent's context (workflows.md, As built:
 * resources and context). Pure: built from the step's definition, its prompt, its tool's
 * manifest and the step catalogue, so the user can judge whether each resource is read
 * the efficient way.
 */

/**
 * Characters per estimated token, as the server's default
 * `threads.preparation.estimated_characters_per_token`; estimates only.
 */
export const ESTIMATED_CHARACTERS_PER_TOKEN = 4;

export interface PromptSection {
  /** The Markdown heading, or `null` for the text before the first heading. */
  readonly heading: string | null;
  readonly placeholders: readonly string[];
  /** Characters of the section's own text, placeholders left out. */
  readonly characters: number;
}

export interface PlaceholderContext {
  readonly name: string;
  readonly reads: readonly ResourceAccess[];
  /** Its place in the compaction's `reduce_in_order`, from 1; `null` if never reduced. */
  readonly reducedAt: number | null;
}

/** `declared`: the step names it; `skills`: on for every step with skills. */
export interface OfferedTool {
  readonly name: string;
  /** Its name as people read it. */
  readonly title: string;
  readonly resource: ResourceKind;
  readonly writes: boolean;
  readonly grant: "declared" | "skills";
}

export interface AgentContext {
  readonly sections: readonly PromptSection[];
  readonly placeholders: readonly PlaceholderContext[];
  /** The prompt's own text and the whole reads of known size, as tokens; the rest is unknown until a run. */
  readonly knownTokens: number;
  readonly promptTokens: number;
  readonly compaction: {
    readonly method: string;
    readonly version: number;
    readonly maximumInputTokens: number | null;
  };
  readonly session: AgentStepDefinition["session"]["mode"];
  readonly tools: readonly OfferedTool[];
  readonly skills: number;
  readonly limits: AgentStepDefinition["limits"];
  /** The context window the step requires (`context_tokens`), if it names one. */
  readonly contextTokens: number | null;
}

export interface ToolContext {
  readonly tool: string;
  readonly builtIn: boolean;
  readonly modelUse: ModelUse | null;
  readonly model: string | null;
  readonly runtime: ToolRuntimeFacts["runtime"] | null;
  /** The step's own limits where it sets them, else the tool's. */
  readonly limits: {
    readonly timeoutSeconds: number | null;
    readonly memoryMegabytes: number | null;
    readonly outputMegabytes: number | null;
  };
}

export interface StepContext {
  readonly reads: readonly ResourceAccess[];
  readonly writes: readonly ResourceAccess[];
  readonly agent: AgentContext | null;
  readonly tool: ToolContext | null;
}

export interface StepContextSources extends ReadSources {
  readonly prompts: ReadonlyMap<string, string>;
  readonly tools: ReadonlyMap<string, ToolRuntimeFacts>;
  readonly dmwTools: ReadonlyMap<string, CatalogueDmwTool>;
  readonly builtInTools: ReadonlyMap<string, BuiltInTool>;
}

/** The context of `step` as a Workflow uses it, its inputs bound as `bindings` say. */
export function stepContext(
  step: StepDefinition,
  bindings: Readonly<Record<string, OutputPartReference>>,
  sources: StepContextSources,
): StepContext {
  switch (step.kind) {
    case "agent":
      return agentStepContext(step, bindings, sources);
    case "tool":
      return toolStepContext(step, bindings, sources);
    case "human":
      return {
        reads: Object.entries(step.inputs).flatMap(([name]) =>
          sourceAccess(name, { source: "input", input: name }, bindings[name], sources),
        ),
        writes: [],
        agent: null,
        tool: null,
      };
    case "talk":
      // A review step offers a talk step; a Workflow never places one (F105).
      return { reads: [], writes: [], agent: null, tool: null };
  }
}

function agentStepContext(
  step: AgentStepDefinition,
  bindings: Readonly<Record<string, OutputPartReference>>,
  sources: StepContextSources,
): StepContext {
  const text = sources.prompts.get(step.prompt) ?? null;
  const reduceOrder = reduceInOrder(step.context_compaction.parameters);
  const placeholders = Object.entries(step.placeholders).map(([name, source]): PlaceholderContext => {
    const reads = sourceAccess(name, source, source.source === "input" ? bindings[source.input] : undefined, sources);
    const position = reduceOrder.indexOf(name);
    return { name, reads, reducedAt: position === -1 ? null : position + 1 };
  });
  const tools = offeredTools(step, sources.dmwTools);
  const sessionRead: ResourceAccess[] =
    step.session.mode === "thread"
      ? [
          {
            resource: "thread_history",
            name: "session",
            access: "session",
            via: "session",
            limits: [],
            size: null,
            from: null,
            reference: null,
          },
        ]
      : [];
  const toolReads = tools
    .filter((tool) => !tool.writes)
    .map((tool): ResourceAccess => ({
      resource: tool.resource,
      name: tool.name,
      access: "search",
      via: tool.name,
      limits: [],
      size: null,
      from: null,
      reference: null,
    }));
  const sections = text === null ? [] : promptSections(text);
  const promptTokens = tokens(sections.reduce((sum, section) => sum + section.characters, 0));
  const wholeBytes = placeholders
    .flatMap((placeholder) => placeholder.reads)
    .reduce((sum, read) => sum + (read.access === "whole" && read.size?.bytes != null ? read.size.bytes : 0), 0);
  const maximum = step.context_compaction.parameters["maximum_input_tokens"];
  const contextRequirement = step.requirements.find((requirement) => requirement.capability === "context_tokens");
  return {
    reads: [...placeholders.flatMap((placeholder) => placeholder.reads), ...sessionRead, ...toolReads],
    writes: [
      {
        resource: step.output.kind === "change_set" ? "change_sets" : "step_output",
        name: step.output.kind,
        access: "whole",
        via: "output",
        limits: [],
        size: null,
        from: null,
        reference: null,
      },
      ...tools
        .filter((tool) => tool.writes)
        .map((tool): ResourceAccess => ({
          resource: tool.resource,
          name: tool.name,
          access: "search",
          via: tool.name,
          limits: [],
          size: null,
          from: null,
          reference: null,
        })),
    ],
    agent: {
      sections,
      placeholders,
      knownTokens: promptTokens + tokens(wholeBytes),
      promptTokens,
      compaction: {
        method: step.context_compaction.method,
        version: step.context_compaction.version,
        maximumInputTokens: typeof maximum === "number" ? maximum : null,
      },
      session: step.session.mode,
      tools,
      skills: step.skills.length,
      limits: step.limits,
      contextTokens:
        contextRequirement !== undefined && "at_least" in contextRequirement ? contextRequirement.at_least : null,
    },
    tool: null,
  };
}

function toolStepContext(
  step: ToolStepDefinition,
  bindings: Readonly<Record<string, OutputPartReference>>,
  sources: StepContextSources,
): StepContext {
  const builtIn = sources.builtInTools.get(step.tool);
  const facts = sources.tools.get(step.tool) ?? null;
  return {
    reads: Object.entries(step.inputs).flatMap(([name, source]) =>
      sourceAccess(name, source, source.source === "input" ? bindings[source.input] : undefined, sources),
    ),
    writes:
      step.propose === null
        ? [
            {
              resource: "step_output",
              name: "outputs",
              access: "whole",
              via: "output",
              limits: [],
              size: null,
              from: null,
              reference: null,
            },
          ]
        : [
            {
              resource: "change_sets",
              name: "propose",
              access: "whole",
              via: "propose",
              limits: [],
              size: null,
              from: null,
              reference: null,
            },
          ],
    agent: null,
    tool: {
      tool: facts?.name ?? step.tool,
      builtIn: builtIn !== undefined,
      modelUse: builtIn?.modelUse ?? facts?.modelUse ?? null,
      model: facts?.model ?? null,
      runtime: facts?.runtime ?? null,
      limits: {
        timeoutSeconds: step.limits?.timeout_seconds ?? facts?.limits.timeoutSeconds ?? null,
        memoryMegabytes: step.limits?.memory_megabytes ?? facts?.limits.memoryMegabytes ?? null,
        outputMegabytes: step.limits?.output_megabytes ?? facts?.limits.outputMegabytes ?? null,
      },
    },
  };
}

/** The tools a turn may call: the step's own, and the skill tools for a step with skills (P-10). */
function offeredTools(step: AgentStepDefinition, catalogue: ReadonlyMap<string, CatalogueDmwTool>): OfferedTool[] {
  const offered = new Map<string, OfferedTool>();
  const add = (name: string, grant: OfferedTool["grant"]) => {
    const tool = catalogue.get(name);
    // A step names only catalogue tools (W-12); one the catalogue lacks is not offered.
    if (tool !== undefined && !offered.has(name)) {
      offered.set(name, { name, title: tool.title, resource: tool.resource, writes: tool.writes, grant });
    }
  };
  for (const name of step.tools.dmw) {
    add(name, "declared");
  }
  if (step.skills.length > 0) {
    for (const tool of catalogue.values()) {
      if (tool.resource === "skills") {
        add(tool.name, "skills");
      }
    }
  }
  return [...offered.values()];
}

/** A prompt split at its Markdown headings, each with the placeholders it holds. */
export function promptSections(text: string): PromptSection[] {
  const sections: PromptSection[] = [];
  let heading: string | null = null;
  let lines: string[] = [];
  const close = () => {
    const body = lines.join("\n");
    const placeholders = placeholderNames(body);
    const own = placeholders.reduce(
      (length, name) => length - countOf(body, `{${name}}`) * (name.length + 2),
      body.length,
    );
    if (heading !== null || body.trim() !== "") {
      sections.push({ heading, placeholders, characters: own });
    }
  };
  for (const line of text.split("\n")) {
    const match = /^#{1,6}\s+(.*)$/.exec(line);
    if (match?.[1] !== undefined) {
      close();
      heading = match[1].trim();
      lines = [line];
    } else {
      lines.push(line);
    }
  }
  close();
  return sections;
}

function reduceInOrder(parameters: Readonly<Record<string, unknown>>): readonly string[] {
  const order = parameters["reduce_in_order"];
  return Array.isArray(order) ? order.filter((name): name is string => typeof name === "string") : [];
}

function countOf(text: string, needle: string): number {
  return text.split(needle).length - 1;
}

export function tokens(characters: number): number {
  return Math.ceil(characters / ESTIMATED_CHARACTERS_PER_TOKEN);
}
