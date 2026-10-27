import { itemIdOf } from "../../../api/content/processDefinitions";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";

/**
 * Which pages are regests (F11; review R3): those "Render the regests" made as its `page`
 * output. Any other Workflow may render HTML too, so the tab names its Workflow by item (the
 * domain library's that renders them; it left the DMW library, ADR-0037 D4) and lists only
 * the pages recorded with that Workflow version and output.
 */
export const REGEST_WORKFLOW_ITEM = "01a17e05-15ef-720c-a5f8-015f9240d418";
export const REGEST_PAGE_OUTPUT = "page";

/** "Render the regests" at the listed model version, or `null` if the project's library lacks it. */
export function regestWorkflowOf(workflows: readonly WorkflowSummary[]): WorkflowSummary | null {
  return workflows.find((workflow) => itemIdOf(workflow.reference) === REGEST_WORKFLOW_ITEM && workflow.outputKinds.includes("html_page")) ?? null;
}
