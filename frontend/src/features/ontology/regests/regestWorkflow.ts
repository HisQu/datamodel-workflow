import { itemIdOf } from "../../../api/content/processDefinitions";
import { coreTypeName, type WorkflowSummary } from "../../../api/content/workflowsApi";

/**
 * Which pages are regests (F11; review R3): those the DMW library's "Render the regests"
 * made as its `page` output. Any other Workflow may render HTML too, so the tab names its
 * Workflow by item (`server/seed/library/items/workflows/render-the-regests.json`) and lists
 * only the pages recorded with that Workflow version and output.
 */
export const REGEST_WORKFLOW_ITEM = "01a17ce3-fdc6-7bf9-b147-62bde778d45c";
export const REGEST_PAGE_OUTPUT = "page";

/** "Render the regests" at the listed model version, or `null` if the project's library lacks it. */
export function regestWorkflowOf(workflows: readonly WorkflowSummary[]): WorkflowSummary | null {
  return workflows.find((workflow) => itemIdOf(workflow.reference) === REGEST_WORKFLOW_ITEM && workflow.outputTypes.some((type) => coreTypeName(type) === "HtmlPage")) ?? null;
}
