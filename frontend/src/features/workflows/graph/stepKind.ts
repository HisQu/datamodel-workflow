import type { GraphNode } from "../model/workflowGraph";

/** The kinds of step a card shows, each with its own slight colour (F61). */
export type StepKind = "tool" | "agent" | "person";

/** A step card's kind; `null` for inputs, sub-workflows and steps that could not be read. */
export function stepKindOf(node: GraphNode): StepKind | null {
  if (node.kind !== "step" || node.step === null) return null;
  switch (node.step.definition.kind) {
    case "tool":
      return "tool";
    case "agent":
      return "agent";
    case "human":
      return "person";
    case "talk": // offered by a review step, never placed in a Workflow (F105)
      return null;
  }
}
