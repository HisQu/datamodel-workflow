import { processTerm } from "../../../../api/content/processTerms";
import { listWorkflows, type WorkflowSummary } from "../../../../api/content/workflowsApi";
import { listHtmlPages, type HtmlPage } from "../../../../api/threads/htmlPagesApi";
import { toUiError } from "../../../../errors/uiError";
import { hasNoContentYet } from "../../../ontology/modelVersions";

/**
 * How a project shows a document with what was added to it (F84 K-07, F63): the Workflow
 * whose `purpose` is `present_documents`, from the project's own items or a library it
 * pins (RG: "Render the regests", Daniel's viewer). Documents owns the slot; the project
 * owns the Workflow. Found by its purpose, never by an item ID, so no corpus's item is named
 * here. Its `page` output is the page Documents frames.
 */
export const PRESENTATION_PAGE_OUTPUT = "page";

/** The project's presentation Workflow at the listed version, or `null` if it has none. */
export function presentationWorkflowOf(workflows: readonly WorkflowSummary[]): WorkflowSummary | null {
  return workflows.find((workflow) => workflow.purpose === "present_documents" && workflow.outputTypes.some((type) => type.type === processTerm("HtmlPage"))) ?? null;
}

/** A project's presentation at its latest model version: its Workflow, and the newest page it made. */
export interface Presentation {
  readonly workflow: WorkflowSummary;
  /** The model version, `<collection>@<commit>`. */
  readonly version: string;
  readonly page: HtmlPage | null;
}

/** The project's presentation, or `null` if none of its Workflows presents documents, or it has no content yet. */
export async function loadPresentation(projectId: string, signal: AbortSignal): Promise<Presentation | null> {
  let listing;
  try {
    listing = await listWorkflows(projectId, null, signal);
  } catch (caught) {
    if (hasNoContentYet(toUiError(caught))) return null;
    throw caught;
  }
  const workflow = presentationWorkflowOf(listing.workflows);
  if (workflow === null) return null;
  const pages = await listHtmlPages(projectId, { contentVersion: listing.version, workflow: workflow.reference, output: PRESENTATION_PAGE_OUTPUT }, 1, signal);
  return { workflow, version: listing.version, page: pages[0] ?? null };
}
