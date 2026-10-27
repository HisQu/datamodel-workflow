import type { TFunction } from "i18next";
import { builtInToolName } from "../../../api/content/processDefinitions";
import { PROCESS_NAMESPACE, type DataTypeRef } from "../../../api/content/workflowsApi";
import type { ValueKind } from "../../../api/content/authoring/selectorDecoders";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import type { Selector } from "../../../api/content/authoring/selectorDecoders";
import type { HumanStepDefinition } from "../../../api/content/authoring/stepDecoders";
import type { GraphNode, GraphPort, SelectionGraphNode, StepGraphNode, TermsGraphNode } from "../model/workflowGraph";

/**
 * The words for one graph node, shared by the graph, the list view and the editor so all
 * say the same: its number, title, kind, one key fact, what it does, whether it is
 * optional, its ports' words, and the full sentence a screen reader announces (UX-22:
 * every symbol has a text alternative).
 */
export interface NodeText {
  readonly title: string;
  readonly kind: string;
  /** The one key fact a collapsed card shows, such as what a step writes. */
  readonly fact: string | null;
  /** What it does, from its definition: the detailed density shows it. */
  readonly does: string | null;
  /** The step's number in its Workflow, such as `1.1` (see `workflowGraph`). */
  readonly number: string | null;
  /** Set for a step that starts only when someone starts it: it is optional. */
  readonly optional: string | null;
  readonly label: string;
}

export function nodeText(node: GraphNode, state: StepProgressState | null, t: TFunction): NodeText {
  const { title, kind, fact, does } = parts(node, t);
  const number = node.kind === "step" || node.kind === "sub_workflow" ? node.number : null;
  const optional = node.kind === "step" && node.start === "on_request" ? t("workflows.node.onRequest") : null;
  const inputs = node.ports.filter((port) => port.direction === "input").map((port) => portSpoken(node, port, t));
  const outputs = node.ports.filter((port) => port.direction === "output" && port.name !== "out").map((port) => portSpoken(node, port, t));
  const sentence = [
    number === null ? null : t("workflows.node.number", { number }),
    `${kind}: ${title}`,
    fact,
    optional,
    inputs.length === 0 ? null : t("workflows.node.takes", { ports: inputs.join(", ") }),
    outputs.length === 0 ? null : t("workflows.node.gives", { ports: outputs.join(", ") }),
    node.band === "input" ? t("workflows.node.isInput") : null,
    (node.kind === "sub_workflow" || node.kind === "artifact") && node.expandable ? t(node.expanded ? "workflows.node.isExpanded" : "workflows.node.isCollapsed") : null,
    state === null ? null : t("workflows.node.state", { state: t(`threads.workflow.states.${state}`) }),
  ];
  return { title, kind, fact, does, number, optional, label: sentence.filter((part) => part !== null).join(". ") };
}

/** A port's name on its card: a slot as the step names it, a step's result by what it is. */
export function portLabel(node: GraphNode, port: GraphPort, t: TFunction): string {
  if (port.direction === "output" && node.kind === "step" && node.step !== null) {
    if (port.name === "result") {
      const definition = node.step.definition;
      const word = definition.kind === "human" && definition.response.kind === "review_output" ? "reviewed" : (port.kinds[0] ?? "result");
      return t(`workflows.node.results.${word}`, { defaultValue: spaced(port.name) });
    }
    if (port.name === "choice") {
      return t("workflows.node.results.choice");
    }
  }
  return spaced(port.name);
}

/**
 * A port's data type as visible text (F40, R-10): one kind, a union as "Text or
 * Annotations", and "Type not declared" where the definition names none. Never guessed.
 */
export function portType(port: GraphPort, t: TFunction): string {
  return kindsText(port.kinds, t);
}

/** Value kinds in words, as `portType` says them: as a Thread names them. */
export function kindsText(kinds: readonly ValueKind[], t: TFunction): string {
  return unionText(
    kinds.map((kind) => t(`threads.toolTurn.valueKinds.${kind}`)),
    t,
  );
}

/**
 * Data types in words (ADR-0032 D1): a core type by its word, a project's type by its
 * class name; "several …" where it takes or gives many.
 */
export function typesText(types: readonly DataTypeRef[], t: TFunction): string {
  return unionText(
    types.map((reference) => {
      const name = reference.type.slice(Math.max(reference.type.lastIndexOf("#"), reference.type.lastIndexOf("/")) + 1);
      const word = reference.type.startsWith(PROCESS_NAMESPACE) ? t(`workflows.node.dataTypes.${name}`, { defaultValue: spaced(name) }) : spaced(name);
      return reference.many ? t("workflows.node.port.many", { type: word }) : word;
    }),
    t,
  );
}

function unionText(words: readonly string[], t: TFunction): string {
  const last = words.at(-1);
  if (last === undefined) {
    return t("workflows.node.port.typeNotDeclared");
  }
  return words.length === 1 ? last : t("workflows.node.port.typeUnion", { kinds: words.slice(0, -1).join(", "), last });
}

/**
 * What a port's card shows: its purpose and its type, "Candidate claims · Annotations".
 * A step's result that is named by its type says it once, as its type.
 */
export function portWords(node: GraphNode, port: GraphPort, t: TFunction): { readonly purpose: string; readonly type: string | null } {
  const purpose = portLabel(node, port, t);
  const type = portType(port, t);
  // "annotations · Annotations" says it once, as the type.
  return purpose.toLocaleLowerCase() === type.toLocaleLowerCase() ? { purpose: type, type: null } : { purpose, type };
}

/** The words of a port's need: Required, Optional, or not declared; `null` for an output. */
export function portNeed(port: GraphPort, t: TFunction): string | null {
  return port.need === null ? null : t(`workflows.node.port.needs.${port.need}`);
}

/** A port in the card's spoken sentence: "Candidate claims · Annotations, required". */
function portSpoken(node: GraphNode, port: GraphPort, t: TFunction): string {
  const { purpose, type } = portWords(node, port, t);
  const need = portNeed(port, t);
  return [type === null ? purpose : `${purpose} · ${type}`, need].filter((part) => part !== null).join(", ");
}

/**
 * What a port's words do not show: whether the step needs an input and whether an edge
 * fills it, or whether a later step uses an output. In a Thread, a port's connection
 * state ("Missing", "Waiting for step 2") is a further fact the Thread view adds.
 */
export function portFacts(port: GraphPort, t: TFunction): string {
  if (port.direction === "input") {
    return [portNeed(port, t), port.connected ? null : t("workflows.node.port.unfilled")].filter((part) => part !== null).join("; ");
  }
  return t(port.connected ? "workflows.node.port.used" : "workflows.node.port.unused");
}

/** A port's tooltip: its purpose and type, then its facts. */
export function portTooltip(node: GraphNode, port: GraphPort, t: TFunction): string {
  const { purpose, type } = portWords(node, port, t);
  return `${type === null ? purpose : `${purpose} · ${type}`}; ${portFacts(port, t)}`;
}

/** How many characters a port's words take on its card, for the card's width (`cardWords`). */
export function portWordsLength(node: GraphNode, port: GraphPort, t: TFunction): number {
  const { purpose, type } = portWords(node, port, t);
  return type === null ? purpose.length : purpose.length + 3 + type.length;
}

function parts(node: GraphNode, t: TFunction): Pick<NodeText, "title" | "kind" | "fact" | "does"> {
  switch (node.kind) {
    case "step":
      if (node.step === null) {
        return { title: node.stepKey, kind: t("workflows.node.kinds.unreadable"), fact: node.reference, does: null };
      }
      return { title: node.step.name, kind: t(`workflows.node.kinds.${node.step.kind}`), fact: stepFact(node, t), does: node.step.description === "" ? null : node.step.description };
    case "sub_workflow":
      if (node.workflow === null) {
        return { title: node.stepKey, kind: t("workflows.node.kinds.unreadable"), fact: node.reference, does: null };
      }
      return {
        title: node.workflow.name,
        kind: t("workflows.node.kinds.sub_workflow"),
        fact: t("workflows.node.facts.subWorkflow", { count: node.stepNames.length, steps: node.stepNames.join(", ") }),
        does: node.workflow.description === "" ? null : node.workflow.description,
      };
    case "artifact":
      return { title: node.artifact.name, kind: t("workflows.node.kinds.artifact"), fact: artifactOrigin(node, t), does: null };
    case "selection":
      return { title: selectionTitle(node, t), kind: t(`workflows.node.selectors.${node.selector.kind}`), fact: selectionFact(node, t), does: null };
    case "terms":
      return { title: termsTitle(node, t), kind: t("workflows.node.kinds.terms"), fact: termsFact(node, t), does: null };
    case "item":
      return { title: node.item.name, kind: t(`reviews.kinds.${node.item.kind}`, { defaultValue: spaced(node.item.kind) }), fact: t("workflows.node.facts.itemWhole"), does: null };
  }
}

/** What a step writes and where it goes, how a person answers, or which tool runs. */
function stepFact(node: StepGraphNode, t: TFunction): string | null {
  const definition = node.step?.definition;
  switch (definition?.kind) {
    case "agent": {
      const output = definition.output;
      if (output.kind === "annotations") {
        return t(output.destination === "knowledge_data" ? "workflows.node.facts.annotationsToData" : "workflows.node.facts.annotations");
      }
      if (output.kind === "change_set") {
        return t(output.required ? "workflows.node.facts.changeSet" : "workflows.node.facts.changeSetOptional");
      }
      return t(output.kind === "instance_data" ? "workflows.node.facts.instanceData" : "workflows.node.facts.text");
    }
    case "human":
      return humanResponseFact(definition.response, t);
    case "tool":
      return toolFact(definition.tool, node, t);
    case undefined:
      return null;
  }
}

/** How a person answers: the card's key fact and the open card's "Answer". */
export function humanResponseFact(response: HumanStepDefinition["response"], t: TFunction): string {
  switch (response.kind) {
    case "review_output":
      return t(response.comment === "required" ? "workflows.node.facts.reviewWithComment" : "workflows.node.facts.review");
    case "choice":
      return t("workflows.node.facts.choice", { options: response.options.map((option) => option.label).join(", ") });
    case "workspace_file":
      return t("workflows.node.facts.workspaceFile", { suffixes: response.suffixes.join(", ") });
    case "text":
      return t("workflows.node.facts.answer");
    case "propose_change":
      return t("workflows.node.facts.proposeChange");
    case "review_change_set":
      return t("workflows.node.facts.reviewChangeSet");
    case "release_part":
      return t("workflows.node.facts.releasePart", { part: t(`workflows.node.releaseParts.${response.part}`) });
    case "keep_memory":
      return t("workflows.node.facts.keepMemory");
    case "review_memory":
      return t("workflows.node.facts.reviewMemory");
  }
}

/** "Built-in run_checks, no model" or "render_annotation_guideline, no model". */
export function toolFact(reference: string, node: StepGraphNode, t: TFunction): string {
  const model = t(`workflows.context.card.model.${node.tool?.modelUse ?? "unknown"}`);
  const builtIn = builtInToolName(reference);
  return builtIn === null ? t("workflows.node.facts.tool", { tool: node.tool?.name ?? t("workflows.node.projectTool"), model }) : t("workflows.node.facts.builtInTool", { tool: builtIn, model });
}

function artifactOrigin(node: Extract<GraphNode, { kind: "artifact" }>, t: TFunction): string {
  const { madeBy } = node.artifact;
  if (madeBy !== null) {
    return t("workflows.node.madeBy", { workflow: node.producer?.name ?? madeBy.workflow });
  }
  // The Workflow that builds it, written out; the settings say this version was made by hand.
  return node.producedBy === "declared" && node.producer !== null ? t("workflows.node.madeBy", { workflow: node.producer.name }) : t("workflows.node.madeByHand");
}

function selectionTitle(node: SelectionGraphNode, t: TFunction): string {
  if (node.item !== null) {
    return node.item.name;
  }
  return node.selector.kind === "competency_questions" && node.selector.tags.length === 0 ? t("workflows.node.allQuestions") : t(`workflows.node.selectors.${node.selector.kind}`);
}

/**
 * What the source holds, and the settings every step reading it shares: a label list's
 * labels, read with guidelines and which examples; the questions, with or without SPARQL.
 */
function selectionFact(node: SelectionGraphNode, t: TFunction): string {
  const { selector } = node;
  switch (selector.kind) {
    case "label_list": {
      const what = [node.count === null ? null : t("workflows.node.facts.labels", { count: node.count }), labelListReadNote(onlyOfKind(node.reads, "label_list"), t)].filter((part) => part !== null && part !== "");
      return what.length === 0 ? t("workflows.node.selectors.label_list") : what.join(", ");
    }
    case "competency_questions": {
      const sparql = sparqlNote(onlyOfKind(node.reads, "competency_questions"), t);
      const questions = selector.tags.length > 0 ? t("workflows.node.facts.taggedQuestions", { tags: selector.tags.join(", ") }) : node.count === null ? null : t("workflows.node.facts.questions", { count: node.count });
      return [questions, sparql].filter((part) => part !== null).join(", ");
    }
    case "few_shot_examples": {
      const maximum = shared(onlyOfKind(node.reads, "few_shot_examples").map((read) => read.maximum_examples));
      return maximum === null ? t("workflows.node.selectors.few_shot_examples") : t("workflows.node.facts.fewShot", { count: maximum });
    }
  }
}

/** "with guidelines, examples that match the entry": what every read of a label list includes. */
export function labelListReadNote(reads: readonly Extract<Selector, { kind: "label_list" }>[], t: TFunction): string {
  const guidelines = shared(reads.map((read) => read.include_guidelines));
  const examples = shared(reads.map((read) => read.include_examples));
  return [guidelines === true ? t("workflows.node.facts.withGuidelines") : null, examples === null || examples === "none" ? null : t(`workflows.node.facts.examples.${examples}`)].filter((part) => part !== null).join(", ");
}

/** "with SPARQL" or "without SPARQL", where every read of the questions agrees; else `null`. */
export function sparqlNote(reads: readonly Extract<Selector, { kind: "competency_questions" }>[], t: TFunction): string | null {
  const sparql = shared(reads.map((read) => read.include_sparql));
  return sparql === null ? null : t(sparql ? "workflows.node.facts.withSparql" : "workflows.node.facts.withoutSparql");
}

/** The one value all share; `null` when they differ or there are none. */
function shared<T>(values: readonly T[]): T | null {
  const [first] = values;
  return first !== undefined && values.every((value) => value === first) ? first : null;
}

function onlyOfKind<K extends Selector["kind"]>(reads: readonly Selector[], kind: K): Extract<Selector, { kind: K }>[] {
  return reads.filter((read): read is Extract<Selector, { kind: K }> => read.kind === kind);
}

/** "Classes of the data model", or the modules it names. */
function termsTitle(node: TermsGraphNode, t: TFunction): string {
  const kinds = node.selector.term_kinds.map((kind) => t(`workflows.node.termKinds.${kind}`));
  // Two kinds are named; more read as "terms", and the settings list them.
  const what = kinds.length === 1 ? (kinds[0] ?? "") : kinds.length === 2 ? t("workflows.node.termKindsMany", { first: kinds[0] ?? "", last: kinds[1] ?? "" }) : t("workflows.node.termKindsAll");
  return node.modules.length === 0 ? t("workflows.node.termsOfModel", { kinds: what }) : t("workflows.node.termsOfModules", { kinds: what, modules: node.modules.join(", ") });
}

/** The properties every read shows with each term: their names, or the item that names them. */
function termsFact(node: TermsGraphNode, t: TFunction): string {
  const properties = shared(node.reads.map((read) => read.annotation_properties.join("\n")));
  if (properties !== null && properties !== "") {
    return t("workflows.node.facts.termProperties", { properties: properties.split("\n").map(propertyName).join(", ") });
  }
  if (node.propertiesFrom !== null) {
    return t("workflows.node.facts.termPropertiesFrom", { item: node.propertiesFrom });
  }
  const render = shared(node.reads.map((read) => read.render));
  return render === null ? t("workflows.node.kinds.terms") : t(`workflows.node.facts.termRender.${render}`);
}

/** `http://example.invalid/petitions#triggerPhrase` → "trigger phrase". */
export function propertyName(iri: string): string {
  const local = iri.split(/[#/]/).at(-1) ?? iri;
  return local.replace(/([a-z])([A-Z])/g, "$1 $2").replaceAll("_", " ").toLowerCase();
}

/** `review_comment` → "review comment". */
function spaced(name: string): string {
  return name.replaceAll("_", " ");
}
