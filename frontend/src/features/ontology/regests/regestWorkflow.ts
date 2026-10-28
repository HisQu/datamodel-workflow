import { itemIdOf } from "../../../api/content/processDefinitions";
import { processTerm } from "../../../api/content/processTerms";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";

/**
 * Which pages are regests (F11; review R3): those "Render the regests" made as its `page`
 * output. Any other Workflow may render HTML too, so the tab names its Workflow by item and
 * lists only the pages recorded with that Workflow version and output. It left the DMW
 * library for a domain library with a new item ID (ADR-0037 D4); model versions that pin an
 * older DMW library still list it by its old ID, so both are recognised.
 */
export const REGEST_WORKFLOW_ITEM = "01a17e05-15ef-720c-a5f8-015f9240d418";
const EARLIER_REGEST_WORKFLOW_ITEM = "01a17ce3-fdc6-7bf9-b147-62bde778d45c";
const REGEST_WORKFLOW_ITEMS: ReadonlySet<string> = new Set([REGEST_WORKFLOW_ITEM, EARLIER_REGEST_WORKFLOW_ITEM]);
export const REGEST_PAGE_OUTPUT = "page";

/** "Render the regests" at the listed model version, or `null` if the project's library lacks it. */
export function regestWorkflowOf(workflows: readonly WorkflowSummary[]): WorkflowSummary | null {
  return workflows.find((workflow) => REGEST_WORKFLOW_ITEMS.has(itemIdOf(workflow.reference)) && workflow.outputTypes.some((type) => type.type === processTerm("HtmlPage"))) ?? null;
}
