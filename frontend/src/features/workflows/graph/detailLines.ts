import type { TFunction } from "i18next";
import type { PlaceholderSource, Selector } from "../../../api/content/authoring/selectorDecoders";
import type {
  AgentStepDefinition,
  HumanStepDefinition,
  ToolStepDefinition,
} from "../../../api/content/authoring/stepDecoders";
import { artifactOrigin } from "../../../api/content/itemOrigin";
import type { OutputPartReference, ProcessCatalogue } from "../../../api/content/processDefinitions";
import { builtInToolName, targetKey } from "../../../api/content/processDefinitions";
import { selectorTargets } from "../../../api/content/processItemsApi";
import { shortReference } from "../../../shared/references/shortReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import type { PlacementAxes } from "../model/placementAxes";
import type {
  ArtifactGraphNode,
  GraphNode,
  SelectionGraphNode,
  StepGraphNode,
  TermsGraphNode,
} from "../model/workflowGraph";
import { humanResponseFact, labelListReadNote, nodeText, propertyName, sparqlNote } from "./nodeText";
import { itemKindText } from "../inputCards/typeWords";

/**
 * An open card's settings as a few readable lines (P-14; design D14): what it does, its
 * prompt, what it reads and how, what it gives, how its agent runs, and when it starts,
 * for each kind of card. Words only, never the definition's JSON. Pure: from the node, the
 * catalogue and the step numbers at its level.
 */

export interface DetailValue {
  readonly text: string;
  /** How it is read or used, in a quieter voice. */
  readonly note?: string;
  readonly code?: boolean;
  /** An address in the app it opens. */
  readonly link?: string;
  /** The link's name for a screen reader, where `text` alone doesn't say what it opens. */
  readonly linkName?: string;
  /** An item version it names: shown by the item's own name, linking to its page; `text` while the name is read or can't be. */
  readonly item?: string;
}

export interface DetailLine {
  /** `workflows.details.labels.<key>`. */
  readonly key: DetailKey;
  readonly values: readonly DetailValue[];
}

export type DetailKey =
  | "does"
  | "prompt"
  | "asks"
  | "reads"
  | "gives"
  | "answer"
  | "agent"
  | "mayCall"
  | "skills"
  | "tool"
  | "starts"
  | "madeBy"
  | "canBeBuiltBy"
  | "holds"
  | "kind"
  | "from"
  | "with"
  | "version";

export interface DetailContext {
  readonly catalogue: ProcessCatalogue;
  /** A step's number at the card's level, by step key; `null` outside the Workflow shown. */
  readonly numberOf: (stepKey: string) => string | null;
  /** The pipeline step that runs just before this one, by key, if any. */
  readonly previousStep: string | null;
  /** The prompt's sections, once read; `null` until then. */
  readonly promptSections: number | null;
  /** The step's placement axes as module B's plan says them (WD-1+3); `null` without a plan. */
  readonly axes: PlacementAxes | null;
}

export function cardDetails(node: GraphNode, context: DetailContext, t: TFunction): DetailLine[] {
  const lines = linesOf(node, context, t);
  return lines.filter((line) => line.values.length > 0);
}

function linesOf(node: GraphNode, context: DetailContext, t: TFunction): DetailLine[] {
  switch (node.kind) {
    case "step":
      return stepLines(node, context, t);
    case "sub_workflow":
      return [
        line("does", node.workflow?.description ?? ""),
        { key: "holds", values: node.stepNames.map((name) => ({ text: name })) },
        line("version", shortReference("version", node.reference)),
      ];
    case "abstract_step":
      return [line("does", node.description)];
    case "artifact":
      return [
        { key: "madeBy", values: makersOf(node, t) },
        {
          key: "canBeBuiltBy",
          values: node.producedBy === "declared" && node.producer !== null ? [workflowLink(node.producer)] : [],
        },
        line("version", shortReference("version", node.artifact.reference)),
      ];
    case "selection":
      return selectionLines(node, t);
    case "terms":
      return termsLines(node, t);
    case "item":
      return [
        line("reads", t("workflows.details.whole")),
        line("version", shortReference("version", node.item.reference)),
      ];
  }
}

/** Under "Made by": the Workflow and the Run that made the version, each linked where recorded; else a hand. */
function makersOf({ artifact, producer }: ArtifactGraphNode, t: TFunction): DetailValue[] {
  const origin = artifactOrigin(artifact.madeBy, producer?.name ?? null);
  if (origin.kind === "hand") return [{ text: t("workflows.node.madeByHand") }];
  const run =
    origin.thread === null
      ? []
      : [
          {
            text: t("workflows.node.openProducerThread"),
            link: appPaths.thread(origin.thread),
            linkName: t("workflows.node.openProducerThreadNamed", { name: artifact.name }),
          },
        ];
  return origin.kind === "run" ? run : [workflowLink(origin), ...run];
}

function workflowLink({ reference, name }: { readonly reference: string; readonly name: string }): DetailValue {
  return { text: name, link: appPaths.workflow(reference) };
}

function stepLines(node: StepGraphNode, context: DetailContext, t: TFunction): DetailLine[] {
  const step = node.step;
  if (step === null) {
    return [line("version", node.reference)];
  }
  const definition = step.definition;
  const head = [line("does", step.description), axesLine(context.axes, t)];
  const starts = startsLine(node, context, t);
  switch (definition.kind) {
    case "agent":
      return [
        ...head,
        {
          key: "prompt",
          values: [
            {
              text: t("workflows.details.openPrompt"),
              link: appPaths.item(definition.prompt),
              ...(context.promptSections === null
                ? {}
                : { note: t("workflows.details.sections", { count: context.promptSections }) }),
            },
          ],
        },
        { key: "reads", values: readValues(definition.placeholders, node.bindings, context, t) },
        { key: "gives", values: [{ text: agentGives(definition, t) }] },
        { key: "agent", values: [{ text: agentRun(definition, t) }] },
        // Each skill by its name, linking to its version: with no Library, the Workflow view is where it is reached (F36).
        {
          key: "skills",
          values: definition.skills.map((use) => ({
            text: itemKindText("skill", t),
            item: use.skill,
            note: t(`workflows.details.skillUse.${use.use}`),
          })),
        },
        // DMW's own tools in words, with no page to open; a project tool links to its version (T-16).
        {
          key: "mayCall",
          values: [
            ...definition.tools.dmw.map((tool) => ({
              text: context.catalogue.dmwToolTitles.get(tool) ?? tool.replaceAll("_", " "),
            })),
            ...definition.tools.item_tools.map((tool) => ({ text: itemKindText("tool", t), item: tool })),
            ...definition.tools.skill_servers.map((server) => ({ text: server, code: true })),
          ],
        },
        starts,
      ];
    case "tool":
      return [
        ...head,
        // A project tool by its name, to open it; a built-in one in words, with no page to open (Johannes, 3 Dec 11:07:
        // "weird that i can'T see which tools we use").
        { key: "tool", values: [toolValue(definition.tool, node, t)] },
        {
          key: "reads",
          values: [
            ...readValues(definition.inputs, node.bindings, context, t),
            ...slotValues(definition, node.bindings, context, t),
          ],
        },
        { key: "gives", values: toolGives(definition, node, t) },
        starts,
      ];
    case "human":
      return [
        ...head,
        line("asks", step.instructions ?? definition.instructions),
        { key: "reads", values: slotValues(definition, node.bindings, context, t) },
        { key: "answer", values: [{ text: humanResponseFact(definition.response, t, node.step?.choiceLabels) }] },
        starts,
      ];
    case "talk":
      // A review step offers a talk step; a Workflow never places one (F105).
      return head;
  }
}

/** Each placeholder or tool input: the source it reads and how. */
function readValues(
  sources: Readonly<Record<string, PlaceholderSource>>,
  bindings: Readonly<Record<string, OutputPartReference>>,
  context: DetailContext,
  t: TFunction,
): DetailValue[] {
  return Object.entries(sources).map(([name, source]) => {
    if (source.source === "input") {
      return inputValue(name, bindings[source.input], context, t);
    }
    const read = selectorRead(source.selector, context, t);
    return {
      text: read.showName ? `${name}: ${read.what}` : read.what,
      ...(read.note === "" ? {} : { note: read.note }),
    };
  });
}

/** Slots no placeholder names: a person's inputs, a tool's slots. */
function slotValues(
  definition: HumanStepDefinition | ToolStepDefinition,
  bindings: Readonly<Record<string, OutputPartReference>>,
  context: DetailContext,
  t: TFunction,
): DetailValue[] {
  const slots = definition.kind === "human" ? definition.inputs : definition.input_slots;
  const named = new Set(
    definition.kind === "tool"
      ? Object.values(definition.inputs).flatMap((source) => (source.source === "input" ? [source.input] : []))
      : [],
  );
  return Object.entries(slots)
    .filter(([slot]) => !named.has(slot))
    .map(([slot, input]) => ({
      ...inputValue(slot, bindings[slot], context, t),
      note: t(input.required ? "workflows.node.port.required" : "workflows.node.port.optional"),
    }));
}

function inputValue(
  name: string,
  binding: OutputPartReference | undefined,
  context: DetailContext,
  t: TFunction,
): DetailValue {
  if (binding === undefined) {
    return { text: `${name}: ${t("workflows.details.unbound")}` };
  }
  const number = context.numberOf(binding.fromStep);
  return {
    text: `${name}: ${t("workflows.details.fromStep", { step: number ?? binding.fromStep, part: binding.part.replaceAll("_", " ") })}`,
  };
}

/** What a selector reads and how; the entry being worked on needs no placeholder name. */
function selectorRead(
  selector: Selector,
  context: DetailContext,
  t: TFunction,
): { readonly what: string; readonly note: string; readonly showName: boolean } {
  const nameOf = (key: string) =>
    context.catalogue.artifacts.get(key)?.name ?? context.catalogue.namedItems.get(key)?.name ?? null;
  const named = selectorTargets(selector).map((target) => nameOf(targetKey(target)) ?? targetKey(target));
  switch (selector.kind) {
    case "subject_text":
      return {
        what: t("workflows.details.entry"),
        note: t(`workflows.details.render.${selector.render}`),
        showName: false,
      };
    case "label_list":
      return {
        what: named[0] ?? t("workflows.node.selectors.label_list"),
        note: labelListReadNote([selector], t),
        showName: true,
      };
    case "item":
      return { what: named[0] ?? "", note: t("workflows.details.whole"), showName: true };
    case "competency_questions":
      return {
        what: t("workflows.node.selectors.competency_questions"),
        note: [selector.tags.length === 0 ? null : selector.tags.join(", "), sparqlNote([selector], t)]
          .filter((part) => part !== null)
          .join(", "),
        showName: true,
      };
    case "ontology_terms":
      return {
        what: t("workflows.node.kinds.terms"),
        note: [
          t(`workflows.details.termFilter.${selector.filter}`),
          t(`workflows.node.facts.termRender.${selector.render}`),
        ].join(", "),
        showName: true,
      };
    case "few_shot_examples":
      return {
        what: t("workflows.node.selectors.few_shot_examples"),
        note: t("workflows.node.facts.fewShot", { count: selector.maximum_examples }),
        showName: true,
      };
    case "earlier_results":
      return { what: t("workflows.details.earlierResults"), note: "", showName: true };
    case "source_scope":
      return { what: t("workflows.context.names.source_scope"), note: "", showName: true };
    case "source_version":
      return { what: t("workflows.context.names.source_version"), note: selector.paths.join(", "), showName: true };
    case "accepted_instance_data":
      return {
        what: t("workflows.context.names.accepted_instance_data"),
        note: selector.version === 2 ? t("workflows.context.names.subject") : "",
        showName: true,
      };
    case "reference_vocabularies":
      return { what: t("workflows.context.names.reference_vocabularies"), note: "", showName: true };
    case "derived_records":
      return { what: t("workflows.context.names.derived_records"), note: selector.record_kind, showName: true };
    case "corpus_documents":
      return {
        what: t("workflows.context.names.corpus_documents"),
        note: (selector.segments ?? []).join(", "),
        showName: true,
      };
  }
}

function agentGives(definition: AgentStepDefinition, t: TFunction): string {
  const output = definition.output;
  const need = t(
    output.kind !== "text" && output.required ? "workflows.node.port.required" : "workflows.node.port.optional",
  );
  switch (output.kind) {
    case "annotations":
      return t(`workflows.details.givesAnnotations.${output.destination}`, { need });
    case "change_set":
      return t("workflows.details.givesChangeSet", {
        need,
        kinds: output.allowed_item_kinds.map((kind) => itemKindText(kind, t)).join(", "),
      });
    case "instance_data":
      return t("workflows.details.givesInstanceData", { need });
    case "text":
      return t("workflows.details.givesText");
  }
}

/** "Needs text, tools and a 32,000-token context. Own session. At most 24,000 input tokens; labels are shortened first." */
function agentRun(definition: AgentStepDefinition, t: TFunction): string {
  const needs = definition.requirements.map((requirement) =>
    "at_least" in requirement && requirement.capability === "context_tokens"
      ? t("workflows.details.contextWindow", { count: requirement.at_least })
      : t(`workflows.details.capabilities.${requirement.capability}`, {
          defaultValue: requirement.capability.replaceAll("_", " "),
        }),
  );
  const maximum = definition.context_compaction.parameters["maximum_input_tokens"];
  const order = definition.context_compaction.parameters["reduce_in_order"];
  const shortened = Array.isArray(order) ? order.filter((name): name is string => typeof name === "string") : [];
  return [
    needs.length === 0 ? null : t("workflows.details.needs", { needs: listText(needs, t) }),
    t(`workflows.details.session.${definition.session.mode}`),
    typeof maximum === "number" ? t("workflows.details.budget", { count: maximum }) : null,
    shortened.length === 0 ? null : t("workflows.details.shortenedFirst", { inputs: shortened.join(", ") }),
  ]
    .filter((part) => part !== null)
    .join(" ");
}

function toolValue(tool: string, node: StepGraphNode, t: TFunction): DetailValue {
  const builtIn = builtInToolName(tool);
  return builtIn === null
    ? { text: node.tool?.name ?? t("workflows.node.projectTool"), link: appPaths.item(tool) }
    : { text: t(`workflows.details.builtInTools.${builtIn}`, { defaultValue: builtIn.replaceAll("_", " ") }) };
}

function toolGives(definition: ToolStepDefinition, node: StepGraphNode, t: TFunction): DetailValue[] {
  const outputs = Object.keys(node.tool?.outputs ?? {}).map((name) => ({ text: name.replaceAll("_", " ") }));
  const proposed =
    definition.propose === null
      ? []
      : [
          {
            text: t("workflows.details.proposes", {
              name: "name" in definition.propose.as ? definition.propose.as.name : t("workflows.details.corpus"),
            }),
          },
        ];
  return [...outputs, ...proposed];
}

/** "Automatically, after step 1. Step version 9a7d4b6, prompt bd3234c." */
function startsLine(node: StepGraphNode, context: DetailContext, t: TFunction): DetailLine {
  const previous =
    context.previousStep === null ? null : (context.numberOf(context.previousStep) ?? context.previousStep);
  const start = t(`workflows.details.start.${node.start}`);
  const definition = node.step?.definition;
  const versions = [
    t("workflows.details.stepVersion", { version: shortReference("version", node.reference) }),
    definition?.kind === "agent"
      ? t("workflows.details.promptVersion", { version: shortReference("version", definition.prompt) })
      : null,
  ]
    .filter((part) => part !== null)
    .join(", ");
  return {
    key: "starts",
    values: [
      { text: previous === null ? start : t("workflows.details.after", { start, step: previous }), note: versions },
    ],
  };
}

function selectionLines(node: SelectionGraphNode, t: TFunction): DetailLine[] {
  const fact = nodeText(node, null, t).fact ?? "";
  return [
    line("holds", fact),
    ...(node.item === null
      ? [line("from", t("workflows.details.wholeContentVersion"))]
      : [line("version", shortReference("version", node.item.reference))]),
  ];
}

function termsLines(node: TermsGraphNode, t: TFunction): DetailLine[] {
  const { selector } = node;
  return [
    line("holds", node.selector.term_kinds.map((kind) => t(`workflows.node.termKinds.${kind}`)).join(", ")),
    line("from", node.modules.length === 0 ? t("workflows.details.wholeDataModel") : node.modules.join(", ")),
    line(
      "reads",
      [
        t(`workflows.details.termFilter.${selector.filter}`),
        t(`workflows.node.facts.termRender.${selector.render}`),
      ].join(", "),
    ),
    {
      key: "with",
      values: [
        ...selector.annotation_properties.map((iri) => ({ text: propertyName(iri), note: iri })),
        ...(node.propertiesFrom === null
          ? []
          : [{ text: t("workflows.node.facts.termPropertiesFrom", { item: node.propertiesFrom }) }]),
      ],
    },
  ];
}

function line(key: DetailKey, text: string): DetailLine {
  return { key, values: text === "" ? [] : [{ text }] };
}

/** Both of Johannes's axes in words (WD-1+3), as the plan gives them: none without a plan, no LLM word while its tool doesn't resolve. */
function axesLine(axes: PlacementAxes | null, t: TFunction): DetailLine {
  if (axes === null) return { key: "kind", values: [] };
  const person = { text: t(axes.needsPerson ? "workflows.axes.needsPerson" : "workflows.axes.inputsCovered") };
  const llm =
    axes.usesLlm === null ? [] : [{ text: t(axes.usesLlm ? "workflows.axes.withLlm" : "workflows.axes.withoutLlm") }];
  return { key: "kind", values: [person, ...llm] };
}

/** "text, tools and a 32,000-token context". */
function listText(parts: readonly string[], t: TFunction): string {
  return parts.length <= 1
    ? (parts[0] ?? "")
    : t("workflows.details.list", { first: parts.slice(0, -1).join(", "), last: parts.at(-1) ?? "" });
}
