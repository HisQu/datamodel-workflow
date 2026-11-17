import type { Decision } from "../../../api/access/decisions";
import { hasNoContentYet, listWorkflows, listWorkflowsGiving, type WorkflowListing, type WorkflowSummary } from "../../../api/content/workflowsApi";
import type { ThreadBindings } from "../../../api/threads/liveMessages";
import { readStartDecision } from "../../../api/threads/startDecisionApi";
import { toUiError } from "../../../errors/uiError";
import { RELEASE_TYPE } from "./releasePermission";

/**
 * The listed Workflows module B would start from nothing at hand that give a release or a kind
 * of one; `null` for a project without content yet, which has nothing to release.
 */
export async function releasingWorkflows(projectId: string, signal: AbortSignal): Promise<WorkflowListing | null> {
  let listing: WorkflowListing;
  try {
    listing = await listWorkflows(projectId, null, signal);
  } catch (caught) {
    if (hasNoContentYet(toUiError(caught))) return null;
    throw caught;
  }
  const giving = await listWorkflowsGiving(projectId, listing.version, RELEASE_TYPE, signal);
  return { ...listing, workflows: listing.workflows.filter((workflow) => giving.has(workflow.reference)) };
}

/** The releasing Workflows as "Release…" offers them, the ones run in the project first, the first chosen. Pure. */
export function releaseOrder(workflows: readonly WorkflowSummary[]): readonly WorkflowSummary[] {
  return [...workflows].sort((left, right) => Number(right.runsInProject) - Number(left.runsInProject));
}

/** What a release starts on: the project content's version, and no corpus or document. Pure. */
export function releaseBindings(contentVersion: string): ThreadBindings {
  return { content_version: contentVersion, corpus_version: null, subject: null };
}

/**
 * Whether the person may start the release "Release…" would start first, as the start route
 * decides it (`start-decision`: the start, and what the Workflow's steps need of whoever answers
 * them, such as releasing; Johannes, 17 Nov 09:07). `null` where there is no release to start,
 * which the preparation says. One source with the start, so the button never says otherwise.
 */
export async function loadReleaseStartDecision(projectId: string, signal: AbortSignal): Promise<Decision | null> {
  const listing = await releasingWorkflows(projectId, signal);
  const first = listing === null ? undefined : releaseOrder(listing.workflows)[0];
  if (listing === null || first === undefined) return null;
  return readStartDecision(projectId, first.reference, releaseBindings(listing.version), signal);
}
