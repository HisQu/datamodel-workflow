import { appPaths } from "../../../app/appPaths";
import type { GraphNode } from "../model/workflowGraph";

/** The page a node's title opens: the step, the sub-workflow or the artifact; `null` if none. */
export function nodeAddress(node: GraphNode): string | null {
  switch (node.kind) {
    case "step":
      return appPaths.item(node.reference);
    case "sub_workflow":
      return node.workflow === null ? null : appPaths.workflow(node.reference);
    case "artifact":
      return appPaths.item(node.artifact.reference);
  }
}
