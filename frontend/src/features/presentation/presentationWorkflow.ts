import { itemIdOf } from "../../api/content/processDefinitions";
import { hasNoContentYet, listWorkflows, type WorkflowSummary } from "../../api/content/workflowsApi";
import { listHtmlPages, type HtmlPage } from "../../api/threads/htmlPagesApi";
import type { ThreadDisplayStatus } from "../../api/threads/liveMessages";
import type { ThreadSummary } from "../../api/threads/threadDecoders";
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
  return { workflow, page: pages.find((page) => page.subject === shown && page.workflow !== null && itemIdOf(page.workflow) === item) ?? null };
}

/** The newest Run of the presentation on the version shown, as the project's live list has it: `waiting` is saved for a connector to be chosen. */
export interface PresentationRun {
  readonly state: "working" | "waiting" | "failed" | "ended";
  readonly threadId: string;
}

const ENDED: ReadonlySet<ThreadDisplayStatus> = new Set(["closed", "done"]);
/** Saved for a connector to be chosen, or waiting for someone to continue it. */
const WAITING: ReadonlySet<ThreadDisplayStatus> = new Set(["offline", "ready"]);
const stateOf = (status: ThreadDisplayStatus): PresentationRun["state"] => (WAITING.has(status) ? "waiting" : status === "failed" ? "failed" : ENDED.has(status) ? "ended" : "working");

/**
 * The newest Run of `workflow` on the version `shown`, from the project's live list: one still
 * working or waiting counts whenever it started; a failed or ended one only if it started since
 * `since` (epoch ms, the newest acceptance), so new results earn a new render.
 */
export function presentationRun(threads: readonly ThreadSummary[], shown: string, workflow: string, since: number): PresentationRun | null {
  const item = itemIdOf(workflow);
  const runs = threads.filter((thread) => thread.subject === shown
    && thread.projection.workflow != null && itemIdOf(thread.projection.workflow.reference) === item);
  const newest = (among: readonly ThreadSummary[]) => among.reduce<ThreadSummary | null>((found, thread) => (found === null || Date.parse(thread.createdAt) > Date.parse(found.createdAt) ? thread : found), null);
  // One still working or waiting anywhere in the list wins over a newer one that failed or ended.
  const live = newest(runs.filter((thread) => { const state = stateOf(thread.projection.display_status); return state === "working" || state === "waiting"; }));
  const chosen = live ?? newest(runs.filter((thread) => Date.parse(thread.createdAt) >= since));
  return chosen === null ? null : { state: stateOf(chosen.projection.display_status), threadId: chosen.threadId };
}

/** What decides whether opening the document renders its page by itself (IM-DOCUMENTS "There by default"). */
export interface RenderFacts {
  readonly page: HtmlPage | null;
  /** When each of the document's accepted results was accepted (ISO 8601). */
  readonly acceptedAt: readonly string[];
  /** Whether the version shown is the document's newest: only that one can be rendered. */
  readonly latest: boolean;
  readonly mayRender: boolean;
  readonly connectorOnline: boolean;
  /** The newest presentation Run, by `presentationRun`. */
  readonly run: PresentationRun | null;
  /** Whether this visit already started one for this version and these results. */
  readonly attempted: boolean;
}

/** Why the page is not rendered by itself, or `null` when opening the document should start it. */
export type RenderHold = "noResults" | "current" | "notLatest" | "noPermission" | "noConnector" | PresentationRun["state"] | "attempted";

export function newestAcceptance(acceptedAt: readonly string[]): number {
  return Math.max(Number.NEGATIVE_INFINITY, ...acceptedAt.map((at) => Date.parse(at)));
}

export function renderHold(facts: RenderFacts): RenderHold | null {
  if (facts.acceptedAt.length === 0) return "noResults";
  if (facts.page !== null && Date.parse(facts.page.recordedAt) >= newestAcceptance(facts.acceptedAt)) return "current";
  if (!facts.latest) return "notLatest";
  if (!facts.mayRender) return "noPermission";
  if (!facts.connectorOnline) return "noConnector";
  // An ended Run since the newest acceptance stored its page, or will show why it made none: its page is read again first.
  if (facts.run !== null) return facts.run.state;
  return facts.attempted ? "attempted" : null;
}
