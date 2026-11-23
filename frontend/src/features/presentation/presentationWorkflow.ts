import { itemIdOf } from "../../api/content/processDefinitions";
import { hasNoContentYet, listWorkflows, type WorkflowSummary } from "../../api/content/workflowsApi";
import { listHtmlPages, type HtmlPage } from "../../api/threads/htmlPagesApi";
import { toUiError } from "../../errors/uiError";
import { parseDocumentVersionRef } from "../../shared/references/contentReferences";

/**
 * How a project shows a document with what was added to it (F84 K-07, IM-DOCUMENTS "Use
 * Daniel's viewer itself"): the Workflow whose `purpose` is `present_documents`, the first in
 * listing order, as the server's start picks it. This part owns the slot; the project owns the
 * Workflow and its page. Found by its purpose, never by an item ID, so no corpus is named here.
 */
export const PRESENTATION_PAGE_OUTPUT = "page";

/** A project's presentation of one document version: its Workflow, and the newest page it made of that version. */
export interface Presentation {
  readonly workflow: WorkflowSummary;
  /** The project content version its Workflow is listed at, where hosting decides a start. */
  readonly contentVersion: string;
  /** When this was read (epoch ms): a Run that ended before it had its page looked for. */
  readonly readAt: number;
  readonly page: HtmlPage | null;
}

/**
 * Pages read to find the newest of the version shown among the document's pages: as many as
 * the server lists at once (its `maximum_entries_per_page` default), so a page hides only
 * behind that many newer renders of the same document (review R2).
 */
const PAGES_READ = 200;

/**
 * The project's presentation of the document version `shown` (`<item id>@<blob>`), or `null`
 * if none of its Workflows presents documents, or it has no content yet. Only a page the
 * presentation Workflow made of exactly this version is shown.
 */
export async function loadPresentation(projectId: string, shown: string, signal: AbortSignal): Promise<Presentation | null> {
  const version = parseDocumentVersionRef(shown);
  if (version === null) return null;
  let listing;
  try {
    listing = await listWorkflows(projectId, null, signal);
  } catch (caught) {
    if (hasNoContentYet(toUiError(caught))) return null;
    throw caught;
  }
  const workflow = listing.workflows.find((each) => each.purpose === "present_documents") ?? null;
  if (workflow === null) return null;
  const pages = await listHtmlPages(projectId, { document: version.documentId, output: PRESENTATION_PAGE_OUTPUT }, PAGES_READ, signal);
  const item = itemIdOf(workflow.reference);
  return { workflow, contentVersion: listing.version, readAt: Date.now(), page: pages.find((page) => page.subject === shown && page.workflow !== null && itemIdOf(page.workflow) === item) ?? null };
}

/**
 * The start's request key while a render is due (IM-DOCUMENTS "There by default"): no page of the
 * version, or one older than its newest acceptance; else `null`. The same due state gives the
 * same key, and the server's start returns the Run a key already made, so a remount, a second
 * tab or a hand start of the same state follows that Run instead of starting another.
 */
export function dueRenderKey(presentation: Presentation, acceptedAt: readonly (string | null)[]): string | null {
  if (acceptedAt.length === 0) return null;
  const newest = Math.max(Number.NEGATIVE_INFINITY, ...acceptedAt.map((at) => (at === null ? Number.NEGATIVE_INFINITY : Date.parse(at))));
  if (presentation.page !== null && Date.parse(presentation.page.recordedAt) >= newest) return null;
  return `due.${itemIdOf(presentation.workflow.reference)}.${Number.isFinite(newest) ? String(newest) : "none"}`;
}
