import type { TFunction } from "i18next";
import { builtInToolName } from "../../../api/content/processDefinitions";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import type { GraphNode } from "../model/workflowGraph";

/**
 * The words for one graph node, shared by the graph and the list view so both say the
 * same: its number, title, what kind of thing it is, one line of detail, whether it is
 * optional, and the full sentence a screen reader announces (UX-22: every symbol has a
 * text alternative).
 */
export interface NodeText {
  readonly title: string;
  readonly kind: string;
  readonly detail: string | null;
  /** The step's number in its Workflow, such as `1.1` (see `workflowGraph`). */
  readonly number: string | null;
  /** Set for a step that starts only when someone starts it: it is optional. */
  readonly optional: string | null;
  readonly label: string;
}

export function nodeText(node: GraphNode, state: StepProgressState | null, t: TFunction): NodeText {
  const { title, kind, detail } = parts(node, t);
  const number = node.kind === "step" || node.kind === "sub_workflow" ? node.number : null;
  const optional = node.kind === "step" && node.start === "on_request" ? t("workflows.node.onRequest") : null;
  const sentence = [
    number === null ? null : t("workflows.node.number", { number }),
    `${kind}: ${title}`,
    detail,
    optional,
    node.band === "input" ? t("workflows.node.isInput") : null,
    node.kind !== "step" && node.expandable ? t(node.expanded ? "workflows.node.isExpanded" : "workflows.node.isCollapsed") : null,
    state === null ? null : t("workflows.node.state", { state: t(`threads.workflow.states.${state}`) }),
  ];
  return { title, kind, detail, number, optional, label: sentence.filter((part) => part !== null).join(". ") };
}

function parts(node: GraphNode, t: TFunction): Pick<NodeText, "title" | "kind" | "detail"> {
  switch (node.kind) {
    case "step":
      if (node.step === null) {
        return { title: node.stepKey, kind: t("workflows.node.kinds.unreadable"), detail: node.reference };
      }
      return {
        title: node.step.name,
        kind: t(`workflows.node.kinds.${node.step.kind}`),
        detail: node.step.tool === null ? null : toolLabel(node.step.tool, t),
      };
    case "sub_workflow":
      return node.workflow === null
        ? { title: node.stepKey, kind: t("workflows.node.kinds.unreadable"), detail: node.reference }
        : { title: node.workflow.name, kind: t("workflows.node.kinds.sub_workflow"), detail: t("workflows.node.steps", { count: node.workflow.steps.length }) };
    case "artifact":
      return { title: node.artifact.name, kind: t("workflows.node.kinds.artifact"), detail: artifactOrigin(node, t) };
    case "selection":
      return {
        title: node.item?.name ?? t(`workflows.node.selectors.${node.selector}`),
        kind: t("workflows.node.kinds.selection"),
        detail: node.item === null ? t("workflows.node.fromModelVersion") : t(`workflows.node.selectors.${node.selector}`),
      };
  }
}

function artifactOrigin(node: Extract<GraphNode, { kind: "artifact" }>, t: TFunction): string {
  const { madeBy } = node.artifact;
  if (madeBy !== null) {
    return t("workflows.node.madeBy", { workflow: node.producer?.name ?? madeBy.workflow });
  }
  return node.producedBy === "declared" && node.producer !== null ? t("workflows.node.builtBy", { workflow: node.producer.name }) : t("workflows.node.madeByHand");
}

/** "Built-in tool run_checks" for `builtin:run_checks@1`; "Project tool" for a tool item. */
export function toolLabel(tool: string, t: TFunction): string {
  const builtIn = builtInToolName(tool);
  return builtIn === null ? t("workflows.node.projectTool") : t("workflows.node.builtInTool", { tool: builtIn });
}
