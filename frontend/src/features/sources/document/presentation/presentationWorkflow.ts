import { processTerm } from "../../../../api/content/processTerms";
import { listWorkflows, type WorkflowSummary } from "../../../../api/content/workflowsApi";
import { listHtmlPages, type HtmlPage } from "../../../../api/threads/htmlPagesApi";
import type { ThreadSummary } from "../../../../api/threads/threadDecoders";
import { toUiError } from "../../../../errors/uiError";
import { hasNoContentYet } from "../../../ontology/modelVersions";

/**
 * How a project shows a document with what was added to it (F84 K-07, F63): the Workflow
 * whose `purpose` is `present_documents`, from the project's own items or a library it
 * pins. Documents owns the slot; the project
 * owns the Workflow. Found by its purpose, never by an item ID, so no corpus's item is named
 * here. Its `page` output is the page Documents frames.
 */
export const PRESENTATION_PAGE_OUTPUT = "page";

/** The project's presentation Workflow at the listed version, or `null` if it has none. */
export function presentationWorkflowOf(workflows: readonly WorkflowSummary[]): WorkflowSummary | null {
  return workflows.find((workflow) => workflow.purpose === "present_documents" && workflow.outputTypes.some((type) => type.type === processTerm("HtmlPage"))) ?? null;
}

/** A project's presentation of one document: its Workflow, and the newest page a version of it made of the document. */
export interface Presentation {
  readonly workflow: WorkflowSummary;
  readonly page: HtmlPage | null;
}

/** Pages read to find the newest of the presentation's Workflow among a document's pages. */
const PAGES_READ = 20;

/**
 * The project's presentation of the document, or `null` if none of its Workflows presents
 * documents, or it has no content yet. A page is one document's (F84 D-07): the newest any
 * version of the Workflow made of any version of the document, at its own model version.
 */
export async function loadPresentation(projectId: string, documentId: string, signal: AbortSignal): Promise<Presentation | null> {
  let listing;
  try {
    listing = await listWorkflows(projectId, null, signal);
  } catch (caught) {
    if (hasNoContentYet(toUiError(caught))) return null;
    throw caught;
  }
  const workflow = presentationWorkflowOf(listing.workflows);
  if (workflow === null) return null;
  const pages = await listHtmlPages(projectId, { document: documentId, output: PRESENTATION_PAGE_OUTPUT }, PAGES_READ, signal);
  const item = itemIdOf(workflow.reference);
  return { workflow, page: pages.find((page) => page.workflow !== null && itemIdOf(page.workflow) === item) ?? null };
}

function itemIdOf(reference: string): string {
  return reference.slice(0, reference.indexOf("@"));
}

/**
 * When a Thread about the document last moved, by the project's live list, or `null`: a
 * render or an acceptance there may have changed what the document shows (review S3).
 */
export function documentActivity(threads: readonly Pick<ThreadSummary, "subject" | "lastEntryAt">[] | null, documentId: string): string | null {
  const about = `${documentId}@`;
  let newest: string | null = null;
  for (const thread of threads ?? []) {
    if (thread.subject?.startsWith(about) === true && (newest === null || thread.lastEntryAt > newest)) newest = thread.lastEntryAt;
  }
  return newest;
}
