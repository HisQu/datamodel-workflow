import {
  referenceOfStep,
  type ArtifactSummary,
  type ProcessCatalogue,
  type StepSummary,
  type WorkflowDefinition,
} from "../../../api/content/processDefinitions";
import type { ListedItem, ProcessItem } from "../../../api/content/processItemsApi";
import { isAbortError } from "../../../api/http/httpClient";
import { reportUiError, toUiError } from "../../../errors/uiError";
import { VERSION_SEPARATOR } from "../../../shared/references/contentReferences";

/**
 * Reads a Workflow and everything the view can open from it: its steps, sub-workflows,
 * the artifacts its steps read, and the Workflows that made those artifacts, wave by wave
 * with the reads of one wave in parallel. Only the Workflow itself must be readable; any
 * other item that fails stays out of the catalogue and is drawn as unresolved.
 */

export interface ProcessReader {
  readItem(reference: string): Promise<ProcessItem>;
  /** The latest version and kind of floating items; a missing one has no version. */
  findLatestItems(itemIds: ReadonlySet<string>): Promise<ReadonlyMap<string, ListedItem>>;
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
  const workflows = new Map([[reference, root.workflow]]);
  const steps = new Map<string, StepSummary>();
  const artifacts = new Map<string, ArtifactSummary>();
  const requested = new Set([reference]);
  let wave: Pending[] = followWorkflow(root.workflow);

  while (wave.length > 0 && requested.size < MAXIMUM_PROCESS_READS) {
    const reads = await readWave(wave.filter(({ reference: next }) => !requested.has(next)), reader);
    wave = [];
    for (const { pending, item } of reads) {
      requested.add(pending.reference);
      if (item?.kind === "workflow") {
        workflows.set(pending.reference, item.workflow);
        wave.push(...followWorkflow(item.workflow));
      } else if (item?.kind === "step") {
        steps.set(pending.reference, item.step);
        wave.push(...followStep(item.step));
      } else if (item?.kind === "artifact" && pending.readAs !== null) {
        artifacts.set(pending.readAs, item.artifact);
        if (item.artifact.madeBy !== null) {
          wave.push({ reference: item.artifact.madeBy.workflow, readAs: null });
        }
      }
    }
    wave = await resolveFloating(wave, reader);
  }
  return { workflow: root.workflow, catalogue: { workflows, steps, artifacts } };
}

/** An item to read; `readAs` is the selector's `item` an artifact is known by, if any. */
interface Pending {
  readonly reference: string;
  readonly readAs: string | null;
}

function followWorkflow(workflow: WorkflowDefinition): Pending[] {
  return workflow.steps.map((step) => ({ reference: referenceOfStep(step), readAs: null }));
}

function followStep(step: StepSummary): Pending[] {
  return step.itemReads.map((read) => ({ reference: read.item, readAs: read.item }));
}

/** Floating reads become the latest version of the item, and only if it is an artifact. */
async function resolveFloating(wave: readonly Pending[], reader: ProcessReader): Promise<Pending[]> {
  const floating = new Set(wave.filter(({ reference }) => !reference.includes(VERSION_SEPARATOR)).map(({ reference }) => reference));
  if (floating.size === 0) {
    return [...wave];
  }
  const latest = await reader.findLatestItems(floating);
  return wave.flatMap((pending): Pending[] => {
    if (!floating.has(pending.reference)) {
      return [pending];
    }
    const listed = latest.get(pending.reference);
    return listed?.kind === "artifact" ? [{ reference: listed.reference, readAs: pending.readAs }] : [];
  });
}

async function readWave(wave: readonly Pending[], reader: ProcessReader) {
  const unique = [...new Map(wave.map((pending) => [`${pending.reference}\n${pending.readAs ?? ""}`, pending])).values()];
  return Promise.all(
    unique.map(async (pending) => {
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
