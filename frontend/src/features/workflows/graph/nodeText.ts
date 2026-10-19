import type { TFunction } from "i18next";
import { builtInToolName } from "../../../api/content/processDefinitions";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import type { GraphNode } from "../model/workflowGraph";

/**
 * The words for one graph node, shared by the graph and the list view so both say the
 * same: its title, what kind of thing it is, one line of detail, and the full sentence a
 * screen reader announces (UX-22: every symbol has a text alternative).
 */
export interface NodeText {
  readonly title: string;
  readonly kind: string;
  readonly detail: string | null;
  readonly label: string;
}

export function nodeText(node: GraphNode, state: StepProgressState | null, t: TFunction): NodeText {
  const { title, kind, detail } = parts(node, t);
  const sentence = [
    `${kind}: ${title}`,
    detail,
    node.band === "input" ? t("workflows.node.isInput") : null,
    node.kind !== "step" && node.expandable ? t(node.expanded ? "workflows.node.isExpanded" : "workflows.node.isCollapsed") : null,
    state === null ? null : t("workflows.node.state", { state: t(`threads.workflow.states.${state}`) }),
  ];
  return { title, kind, detail, label: sentence.filter((part) => part !== null).join(". ") };
}

function parts(node: GraphNode, t: TFunction): Omit<NodeText, "label"> {
  switch (node.kind) {
    case "step": {
      const onRequest = node.start === "on_request" ? t("workflows.node.onRequest") : null;
      if (node.step === null) {
        return { title: node.stepKey, kind: t("workflows.node.kinds.unreadable"), detail: node.reference };
      }
      const tool = node.step.tool === null ? null : toolLabel(node.step.tool, t);
      return {
        title: node.step.name,
        kind: t(`workflows.node.kinds.${node.step.kind}`),
        detail: [tool, onRequest].filter((part) => part !== null).join(" · ") || null,
      };
    }
    case "sub_workflow":
      return node.workflow === null
        ? { title: node.stepKey, kind: t("workflows.node.kinds.unreadable"), detail: node.reference }
        : { title: node.workflow.name, kind: t("workflows.node.kinds.sub_workflow"), detail: t("workflows.node.steps", { count: node.workflow.steps.length }) };
    case "artifact":
      return {
        title: node.artifact.name,
        kind: t("workflows.node.kinds.artifact"),
        detail:
          node.artifact.madeBy === null
            ? t("workflows.node.madeByHand")
            : t("workflows.node.madeBy", { workflow: node.producer?.name ?? node.artifact.madeBy.workflow }),
      };
  }
}

/** "Built-in tool run_checks" for `builtin:run_checks@1`; "Project tool" for a tool item. */
export function toolLabel(tool: string, t: TFunction): string {
  const builtIn = builtInToolName(tool);
  return builtIn === null ? t("workflows.node.projectTool") : t("workflows.node.builtInTool", { tool: builtIn });
}
