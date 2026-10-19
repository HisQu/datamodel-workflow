import type { WorkflowListing } from "../../../api/content/workflowsApi";
import type { ThreadBindings } from "../../../api/threads/liveMessages";
import { VERSION_SEPARATOR } from "../../../shared/references/contentReferences";

/**
 * Forking onto the newest versions (FR-THREAD-2, T-10): the fork keeps its history but runs
 * on the latest model version and on the version of its Workflow in that model, so a change
 * merged since (a prompt, a step) runs in the fork while the original stays as it was.
 */

export interface ForkVersions {
  readonly bindings: ThreadBindings;
  readonly workflow: string | null;
}

/**
 * The bindings and Workflow of a fork onto `latest`: the same document and corpus, the newest
 * model version, and the Workflow with the same item ID in it. `null` if the Workflow is no
 * longer in the newest model, so the fork cannot follow it.
 */
export function forkOntoNewest(current: ForkVersions, latest: WorkflowListing): ForkVersions | null {
  const bindings = { ...current.bindings, content_version: latest.version };
  if (current.workflow === null) {
    return { bindings, workflow: null };
  }
  const itemId = itemIdOf(current.workflow);
  const newest = latest.workflows.find((candidate) => itemIdOf(candidate.reference) === itemId);
  return newest === undefined ? null : { bindings, workflow: newest.reference };
}

/** Whether the fork would run anything else than the original does at the fork point. */
export function changesVersions(current: ForkVersions, chosen: ForkVersions): boolean {
  return chosen.workflow !== current.workflow || chosen.bindings.content_version !== current.bindings.content_version;
}

function itemIdOf(reference: string): string {
  const separator = reference.indexOf(VERSION_SEPARATOR);
  return separator === -1 ? reference : reference.slice(0, separator);
}
