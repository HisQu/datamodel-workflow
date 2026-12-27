import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import type { ItemSelector } from "../../../api/content/authoring/selectorDecoders";
import { readStepCatalogue } from "../../../api/content/authoring/stepCatalogueApi";
import type { StepDefinition } from "../../../api/content/authoring/stepDecoders";
import {
  readArtifactFacts,
  readBoundVocabularies,
  readToolRuntime,
  type ArtifactFacts,
  type BoundVocabulary,
  type ToolRuntimeFacts,
} from "../../../api/content/contextSourcesApi";
import { builtInToolName, type ProcessCatalogue } from "../../../api/content/processDefinitions";
import { countItemsByKind } from "../../../api/content/processItemsApi";
import { isAbortError } from "../../../api/http/httpClient";
import type { StepContextSources } from "./stepContext";

/**
 * Reads what the context map needs beyond the loaded Workflow (workflows.md, As built:
 * resources and context): each step's whole definition, its prompt or its tool's manifest,
 * the step catalogue's tools, the artifacts' sizes, the bound reference vocabularies and the
 * project's item counts. One read that fails leaves its fact unknown, never guessed.
 */

export interface ContextSources {
  /** By step `VersionRef`. */
  readonly definitions: ReadonlyMap<string, StepDefinition>;
  readonly sources: StepContextSources;
}

/** `stepReferences`: the steps to read in full, the ones the map shows. */
export async function loadContextSources(
  projectId: string,
  catalogue: ProcessCatalogue,
  stepReferences: readonly string[],
  signal: AbortSignal,
): Promise<ContextSources> {
  const artifactEntries = [...catalogue.artifacts.entries()];
  const [definitions, stepCatalogue, vocabularies, itemCounts, artifactFacts] = await Promise.all([
    readAll(stepReferences, async (reference) => {
      const item = await readAuthoredItem(reference, signal);
      return item.content?.kind === "step" ? item.content.definition : null;
    }),
    readStepCatalogue(projectId, signal),
    orEmpty(readBoundVocabularies(projectId, null, signal), [] as readonly BoundVocabulary[]),
    orEmpty(countItemsByKind(projectId, signal), new Map<string, number>() as ReadonlyMap<string, number>),
    readAll(
      artifactEntries.map(([, artifact]) => artifact.reference),
      (reference) => readArtifactFacts(reference, signal),
    ),
  ]);
  const promptReferences = [...definitions.values()].flatMap((step) => (step.kind === "agent" ? [step.prompt] : []));
  const toolReferences = [...definitions.values()].flatMap((step) =>
    step.kind === "tool" && builtInToolName(step.tool) === null ? [step.tool] : [],
  );
  const [prompts, tools] = await Promise.all([
    readAll(promptReferences, async (reference) => {
      const item = await readAuthoredItem(reference, signal);
      return item.content?.kind === "prompt" ? item.content.definition.text : null;
    }),
    readAll<ToolRuntimeFacts>(toolReferences, (reference) => readToolRuntime(reference, signal)),
  ]);
  const artifacts = new Map<string, { readonly name: string; readonly facts: ArtifactFacts | null }>(
    artifactEntries.map(([key, artifact]) => [
      key,
      { name: artifact.name, facts: artifactFacts.get(artifact.reference) ?? null },
    ]),
  );
  return {
    definitions,
    sources: {
      artifacts,
      namedItems: new Map([...catalogue.namedItems.entries()].map(([key, item]) => [key, item.name])),
      itemReferences: new Map([
        ...artifactEntries.map(([key, artifact]) => [key, artifact.reference] as const),
        ...[...catalogue.namedItems.entries()].map(([key, item]) => [key, item.reference] as const),
      ]),
      vocabularies,
      itemCounts,
      keyOf: selectorKey,
      prompts,
      tools,
      dmwTools: new Map(stepCatalogue.dmwTools.map((tool) => [tool.name, tool])),
      builtInTools: new Map(stepCatalogue.builtInTools.map((tool) => [tool.reference, tool])),
    },
  };
}

/** The key the catalogue stores a selector's item under (`targetKey`). */
export function selectorKey(selector: ItemSelector): string {
  if ("role" in selector) {
    return `role:${selector.role}`;
  }
  return "version" in selector ? selector.version : selector.item;
}

/** Each reference read once; a failed or empty read is left out. */
async function readAll<T>(
  references: readonly string[],
  read: (reference: string) => Promise<T | null>,
): Promise<ReadonlyMap<string, T>> {
  const unique = [...new Set(references)];
  const results = await Promise.all(
    unique.map(async (reference) => [reference, await orEmpty(read(reference), null)] as const),
  );
  return new Map(results.flatMap(([reference, value]) => (value === null ? [] : [[reference, value] as const])));
}

async function orEmpty<T>(read: Promise<T>, empty: T): Promise<T> {
  try {
    return await read;
  } catch (caught) {
    if (isAbortError(caught)) {
      throw caught;
    }
    return empty;
  }
}
