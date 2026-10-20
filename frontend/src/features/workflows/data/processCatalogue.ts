import {
  itemIdOf,
  referenceOfStep,
  targetKey,
  type ArtifactSummary,
  type ItemTarget,
  type NamedItem,
  type ProcessCatalogue,
  type StepSummary,
  type WorkflowDefinition,
} from "../../../api/content/processDefinitions";
import type { ListedItem, ProcessItem } from "../../../api/content/processItemsApi";
import { isAbortError } from "../../../api/http/httpClient";
import { reportUiError, toUiError } from "../../../errors/uiError";

/**
 * Reads a Workflow and everything the view can open from it: its steps, sub-workflows,
 * the items its steps' selectors name (by ID, version or role), and the Workflows that
 * made those artifacts, wave by wave with the reads of one wave in parallel. Only the
 * Workflow itself must be readable; any other item that fails stays out of the catalogue
 * and is drawn as unresolved.
 */

export interface ProcessReader {
  readItem(reference: string): Promise<ProcessItem>;
  /** The latest version, kind and name of floating items; a missing one has no version. */
  findLatestItems(itemIds: ReadonlySet<string>): Promise<ReadonlyMap<string, ListedItem>>;
  /** Role name → item ID from the project's bindings (PG-5); empty without them. */
  findRoleBindings(): Promise<ReadonlyMap<string, string>>;
  /** The `VersionRef`s of the project's Workflows. */
  listWorkflows(): Promise<readonly string[]>;
}

export interface LoadedProcess {
  readonly workflow: WorkflowDefinition;
  readonly catalogue: ProcessCatalogue;
}

/** A guard against runaway reads; a seed Workflow needs a few dozen. */
export const MAXIMUM_PROCESS_READS = 200;

export async function loadProcess(reference: string, reader: ProcessReader): Promise<LoadedProcess> {
  const root = await reader.readItem(reference);
  if (root.kind !== "workflow") {
    throw new Error(`${reference} is not a Workflow`);
  }
  const catalogue = new CatalogueReader(reader, reference, root.workflow);
  await catalogue.read(followWorkflow(root.workflow), true);
  const declaredProducers = await findDeclaredProducers(catalogue, reader);
  return {
    workflow: root.workflow,
    catalogue: {
      workflows: catalogue.workflows,
      steps: catalogue.steps,
      artifacts: catalogue.artifacts,
      namedItems: catalogue.namedItems,
      declaredProducers,
    },
  };
}

/** A process item to read, or an item a selector names, stored under its `targetKey`. */
type Wanted = { readonly kind: "process"; readonly reference: string } | { readonly kind: "target"; readonly key: string; readonly target: ItemTarget };

/** A read to make: `key` is set for a selector's item. */
interface Pending {
  readonly reference: string;
  readonly key: string | null;
}

class CatalogueReader {
  readonly workflows = new Map<string, WorkflowDefinition>();
  readonly steps = new Map<string, StepSummary>();
  readonly artifacts = new Map<string, ArtifactSummary>();
  readonly namedItems = new Map<string, NamedItem>();
  private readonly requested = new Set<string>();
  private roles: Promise<ReadonlyMap<string, string>> | null = null;

  constructor(
    private readonly reader: ProcessReader,
    reference: string,
    workflow: WorkflowDefinition,
  ) {
    this.workflows.set(reference, workflow);
    this.requested.add(requestKey({ reference, key: null }));
  }

  /** Reads `wanted` and what it leads to; a step's selector items only with `followReads`. */
  async read(wanted: readonly Wanted[], followReads: boolean): Promise<void> {
    let wave = await this.resolve(wanted);
    while (wave.length > 0 && this.requested.size < MAXIMUM_PROCESS_READS) {
      const fresh = [...new Map(wave.map((pending) => [requestKey(pending), pending])).entries()].filter(([key]) => !this.requested.has(key));
      for (const [key] of fresh) {
        this.requested.add(key);
      }
      const next: Wanted[] = [];
      for (const { pending, item } of await readWave(fresh.map(([, pending]) => pending), this.reader)) {
        if (item !== null) {
          next.push(...this.keep(pending, item, followReads));
        }
      }
      wave = await this.resolve(next);
    }
  }

  /** The item a target names, as an ID: a role through the project's bindings. */
  async itemIdOf(target: ItemTarget): Promise<string | null> {
    switch (target.by) {
      case "item":
        return target.item;
      case "version":
        return itemIdOf(target.version);
      case "role":
        return (await this.roleBindings()).get(target.role) ?? null;
    }
  }

  private keep(pending: Pending, item: ProcessItem, followReads: boolean): Wanted[] {
    if (pending.key !== null) {
      if (item.kind === "artifact") {
        this.artifacts.set(pending.key, item.artifact);
        return item.artifact.madeBy === null ? [] : [{ kind: "process", reference: item.artifact.madeBy.workflow }];
      }
      if (item.kind === "other") {
        this.namedItems.set(pending.key, item.item);
      }
      return [];
    }
    if (item.kind === "workflow") {
      this.workflows.set(pending.reference, item.workflow);
      return followWorkflow(item.workflow);
    }
    if (item.kind === "step") {
      this.steps.set(pending.reference, item.step);
      return followReads ? followStep(item.step) : [];
    }
    return [];
  }

  /**
   * Floating targets become the latest version of the item: an artifact is read for who
   * made it; any other item is known from the listing alone.
   */
  private async resolve(wanted: readonly Wanted[]): Promise<Pending[]> {
    const pending: Pending[] = [];
    const floating = new Map<string, string>();
    for (const entry of wanted) {
      if (entry.kind === "process") {
        pending.push({ reference: entry.reference, key: null });
      } else if (entry.target.by === "version") {
        pending.push({ reference: entry.target.version, key: entry.key });
      } else {
        const itemId = await this.itemIdOf(entry.target);
        if (itemId !== null) {
          floating.set(entry.key, itemId);
        }
      }
    }
    if (floating.size === 0) {
      return pending;
    }
    const latest = await this.reader.findLatestItems(new Set(floating.values()));
    for (const [key, itemId] of floating) {
      const listed = latest.get(itemId);
      if (listed?.kind === "artifact") {
        pending.push({ reference: listed.reference, key });
      } else if (listed !== undefined) {
        this.namedItems.set(key, { reference: listed.reference, name: listed.name, kind: listed.kind });
      }
    }
    return pending;
  }

  private roleBindings(): Promise<ReadonlyMap<string, string>> {
    this.roles ??= this.reader.findRoleBindings();
    return this.roles;
  }
}

function requestKey(pending: Pending): string {
  return pending.key === null ? pending.reference : `${pending.reference}\n${pending.key}`;
}

function followWorkflow(workflow: WorkflowDefinition): Wanted[] {
  return workflow.steps.map((step) => ({ kind: "process", reference: referenceOfStep(step) }));
}

function followStep(step: StepSummary): Wanted[] {
  return step.selectorReads.flatMap((read) => read.targets.map((target): Wanted => ({ kind: "target", key: targetKey(target), target })));
}

/**
 * For each artifact no Workflow run made (seeded, or edited by hand): the project's
 * Workflow with a step that proposes it, read like any other input so that it opens in
 * place. The first in the project's listing wins.
 */
async function findDeclaredProducers(catalogue: CatalogueReader, reader: ProcessReader): Promise<ReadonlyMap<string, string>> {
  const unmade = new Set([...catalogue.artifacts.values()].filter((artifact) => artifact.madeBy === null).map((artifact) => itemIdOf(artifact.reference)));
  if (unmade.size === 0) {
    return new Map();
  }
  const workflows = await reader.listWorkflows();
  await catalogue.read(
    workflows.map((reference) => ({ kind: "process", reference })),
    false,
  );
  const producers = new Map<string, string>();
  for (const reference of workflows) {
    for (const use of catalogue.workflows.get(reference)?.steps ?? []) {
      const proposes = use.kind === "step" ? (catalogue.steps.get(use.step)?.proposes ?? null) : null;
      const itemId = proposes === null ? null : await catalogue.itemIdOf(proposes);
      if (itemId !== null && unmade.has(itemId) && !producers.has(itemId)) {
        producers.set(itemId, reference);
      }
    }
  }
  const producerSteps = [...new Set(producers.values())].flatMap((reference) => catalogue.workflows.get(reference)?.steps ?? []);
  await catalogue.read(
    producerSteps.flatMap((use) => {
      const step = use.kind === "step" ? catalogue.steps.get(use.step) : undefined;
      return step === undefined ? [] : followStep(step);
    }),
    true,
  );
  return producers;
}

async function readWave(wave: readonly Pending[], reader: ProcessReader) {
  return Promise.all(
    wave.map(async (pending) => {
      try {
        return { pending, item: await reader.readItem(pending.reference) };
      } catch (caught) {
        if (isAbortError(caught)) {
          throw caught;
        }
        reportUiError(toUiError(caught));
        return { pending, item: null };
      }
    }),
  );
}
