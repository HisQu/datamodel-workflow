import type { ApiSchema } from "../../../api/apiSchema";
import type { ArtifactFacts, BoundVocabulary } from "../../../api/content/contextSourcesApi";
import type { ToolResource } from "../../../api/content/authoring/stepCatalogueApi";
import type { ItemSelector, PlaceholderSource, Selector } from "../../../api/content/authoring/selectorDecoders";
import type { OutputPartReference } from "../../../api/content/processDefinitions";

/**
 * How one resource reaches a step (workflows.md, As built: resources and context): which
 * resource, how it is read, what limits it, and how big it is where that is known. Pure:
 * everything comes from the step's definition and what the server reports.
 */

/** What a step reads or writes. The DMW tools' resources plus what selectors and inputs read. */
export type ResourceKind =
  ToolResource | "examples" | "artifact" | "workspace_files" | "label_list" | "earlier_step" | "knowledge_data";

/**
 * `whole`: rendered into the context in full; `selection`: a selector picks part of it,
 * within its limit; `search`: an MCP tool the agent calls on demand; `step_input`: an
 * earlier step's output, as big as that run made it; `session`: the agent session carries
 * it from turn to turn; `file`: a tool reads the file itself, outside the context.
 */
export type AccessMode = "whole" | "selection" | "search" | "step_input" | "session" | "file";

/** One fact that bounds a read, rendered as `workflows.context.limits.<key>`. */
export interface LimitFact {
  readonly key: string;
  readonly value: string | number;
}

export interface ResourceSize {
  readonly items: number | null;
  readonly bytes: number | null;
  /** For a reference vocabulary: its terms. */
  readonly terms: number | null;
}

export interface ResourceAccess {
  readonly resource: ResourceKind;
  /** What it is: an item's name, a selector's subject, or a tool name. */
  readonly name: string;
  readonly access: AccessMode;
  /** The placeholder, tool input or tool it comes through. */
  readonly via: string;
  readonly limits: readonly LimitFact[];
  readonly size: ResourceSize | null;
  /** For `step_input`: the step and part it comes from. */
  readonly from: OutputPartReference | null;
  /** The exact item version read, which its name links to; `null` where none is known. */
  readonly reference: string | null;
}

/** What the reads resolve against, by the selector target's key (`targetKey`). */
export interface ReadSources {
  readonly artifacts: ReadonlyMap<string, { readonly name: string; readonly facts: ArtifactFacts | null }>;
  readonly namedItems: ReadonlyMap<string, string>;
  /** The exact version of each artifact and named item, by the same key. */
  readonly itemReferences: ReadonlyMap<string, string>;
  readonly vocabularies: readonly BoundVocabulary[];
  /** Items of each kind at the latest content version. */
  readonly itemCounts: ReadonlyMap<string, number>;
  /** The key a selector's item has in `artifacts` and `namedItems` (`targetKey`). */
  readonly keyOf: (selector: ItemSelector) => string;
}

const NO_SIZE = null;

/** The reads of one placeholder or tool input. */
export function sourceAccess(
  via: string,
  source: PlaceholderSource,
  binding: OutputPartReference | undefined,
  sources: ReadSources,
): ResourceAccess[] {
  if (source.source === "input") {
    return [
      {
        resource: "earlier_step",
        name: source.input,
        access: "step_input",
        via,
        limits: [],
        size: NO_SIZE,
        from: binding ?? null,
        reference: null,
      },
    ];
  }
  return selectorAccess(via, source.selector, sources);
}

function selectorAccess(via: string, selector: Selector, sources: ReadSources): ResourceAccess[] {
  const access = (
    resource: ResourceKind,
    name: string,
    mode: AccessMode,
    limits: LimitFact[],
    size: ResourceSize | null,
    reference: string | null = null,
  ): ResourceAccess => ({
    resource,
    name,
    access: mode,
    via,
    limits,
    size,
    from: null,
    reference,
  });
  switch (selector.kind) {
    case "earlier_results":
      return [access("earlier_step", "earlier_results", "step_input", [], NO_SIZE)];
    case "accepted_instance_data":
      // Version 2 reads only what was accepted on the Thread's subject document (F84 D-07).
      return [
        selector.version === 2
          ? access(
              "knowledge_data",
              "accepted_instance_data",
              "selection",
              [{ key: "scope", value: "subject" }],
              NO_SIZE,
            )
          : access("knowledge_data", "accepted_instance_data", "whole", [], NO_SIZE),
      ];
    case "reference_vocabularies":
      // Each bound vocabulary's Turtle, sent by reference whatever its size (TR-B1b-01).
      return sources.vocabularies.map((vocabulary) =>
        access(
          "artifact",
          vocabulary.name,
          "whole",
          [],
          { items: null, bytes: null, terms: vocabulary.terms },
          vocabulary.version,
        ),
      );
    case "subject_text":
      return [
        access(
          "corpus",
          "subject",
          "whole",
          [
            { key: "scope", value: typeof selector.scope === "string" ? selector.scope : selector.scope.segment_type },
            { key: "render", value: selector.render },
          ],
          NO_SIZE,
        ),
      ];
    case "source_scope":
      return [access("corpus", "source_scope", "selection", [], NO_SIZE)];
    case "derived_records":
      return [access("corpus", "derived_records", "selection", [], NO_SIZE)];
    case "corpus_documents":
      return [
        access(
          "corpus",
          "corpus_documents",
          "whole",
          (selector.segments ?? []).map((segment) => ({ key: "segment", value: segment })),
          NO_SIZE,
        ),
      ];
    case "source_version":
      return [
        access(
          "workspace_files",
          "source_version",
          selector.paths.length === 0 ? "whole" : "selection",
          selector.paths.map((path) => ({ key: "path", value: path })),
          NO_SIZE,
        ),
      ];
    case "ontology_terms":
      return [
        access(
          "model",
          "ontology_terms",
          selector.filter === "all" ? "whole" : "selection",
          [
            { key: "filter", value: selector.filter },
            { key: "term_kinds", value: selector.term_kinds.join(", ") },
            { key: "render", value: selector.render },
            ...(selector.modules.length === 0 ? [] : [{ key: "modules", value: selector.modules.length }]),
          ],
          counted(sources, "ontology_module"),
        ),
      ];
    case "competency_questions":
      return [
        access(
          "model",
          "competency_questions",
          selector.tags.length === 0 ? "whole" : "selection",
          [
            ...(selector.tags.length === 0 ? [] : [{ key: "tags", value: selector.tags.join(", ") }]),
            { key: "include_sparql", value: String(selector.include_sparql) },
          ],
          counted(sources, "competency_question"),
        ),
      ];
    case "few_shot_examples":
      return [
        access(
          "examples",
          "few_shot_examples",
          "selection",
          [
            { key: "maximum_examples", value: selector.maximum_examples },
            { key: `examples_by_${selector.examples.source}`, value: exampleSourceValue(selector.examples) },
            { key: "include_notes", value: String(selector.include_notes) },
          ],
          counted(sources, "few_shot_example"),
        ),
      ];
    case "label_list": {
      const key = sources.keyOf(selector.label_list);
      return [
        access(
          "label_list",
          sources.namedItems.get(key) ?? key,
          "whole",
          [
            { key: "include_guidelines", value: String(selector.include_guidelines) },
            { key: "include_examples", value: selector.include_examples },
          ],
          NO_SIZE,
          sources.itemReferences.get(key) ?? null,
        ),
      ];
    }
    case "item":
      return itemAccess(via, selector.item, sources);
  }
}

/** An item read whole, with its size when it is an artifact. */
function itemAccess(via: string, item: ItemSelector, sources: ReadSources): ResourceAccess[] {
  const key = sources.keyOf(item);
  const artifact = sources.artifacts.get(key);
  if (artifact === undefined) {
    return [
      {
        resource: "artifact",
        name: sources.namedItems.get(key) ?? key,
        access: "whole",
        via,
        limits: [],
        size: NO_SIZE,
        from: null,
        reference: sources.itemReferences.get(key) ?? null,
      },
    ];
  }
  return [
    {
      resource: "artifact",
      name: artifact.name,
      access: "whole",
      via,
      limits: [],
      size: artifact.facts === null ? NO_SIZE : { items: null, bytes: artifact.facts.bytes, terms: null },
      from: null,
      reference: sources.itemReferences.get(key) ?? null,
    },
  ];
}

function counted(sources: ReadSources, kind: string): ResourceSize | null {
  const items = sources.itemCounts.get(kind);
  return items === undefined ? NO_SIZE : { items, bytes: null, terms: null };
}

function exampleSourceValue(examples: ApiSchema<"FewShotExamplesSelector">["examples"]): string | number {
  switch (examples.source) {
    case "ranking":
      return examples.input;
    case "tags":
      return examples.tags.join(", ");
    case "items":
      return examples.items.length;
  }
}
