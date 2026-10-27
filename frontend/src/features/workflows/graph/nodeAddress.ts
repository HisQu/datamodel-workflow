import { appPaths } from "../../../shared/routing/appPaths";
import type { GraphNode } from "../model/workflowGraph";

/**
 * The page a node's title opens: the step, sub-workflow, artifact or selected item; `null` if
 * none. A readable step opens editable, from within the Workflow it is in, which pins the
 * version it saves: opening a step and editing it are one action (F36, F40), and its card's
 * Edit… goes here too.
 */
export function nodeAddress(node: GraphNode): string | null {
  switch (node.kind) {
    case "step":
      return node.step === null ? appPaths.item(node.reference) : appPaths.workflowEditStep(node.inWorkflow, node.stepKey);
    case "sub_workflow":
      return node.workflow === null ? null : appPaths.workflow(node.reference);
    case "artifact":
      return appPaths.item(node.artifact.reference);
    case "selection":
      return node.item === null ? null : appPaths.item(node.item.reference);
    case "terms":
      return appPaths.ontology();
    case "item":
      return appPaths.item(node.item.reference);
  }
}
