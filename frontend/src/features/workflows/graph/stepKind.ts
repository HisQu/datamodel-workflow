import type { GraphNode } from "../model/workflowGraph";

/** The kinds of step a card shows, each with its own slight colour (F61). */
export type StepKind = "tool" | "agent" | "person";

/** A step definition's `kind`, as the server names it. */
export type StepDefinitionKind = "agent" | "human" | "tool" | "talk";

/**
 * A step definition's kind as the cards colour it: a `human` step is a person's. A `talk` step
 * has no card: a review step offers it, and no Workflow places it (F105).
 */
export function stepKindOfDefinition(kind: StepDefinitionKind): StepKind | null {
  switch (kind) {
    case "agent":
    case "tool":
      return kind;
    case "human":
      return "person";
    case "talk":
      return null;
  }
}

/** A step card's kind; `null` for inputs, sub-workflows and steps that could not be read. */
export function stepKindOf(node: GraphNode): StepKind | null {
  return node.kind !== "step" || node.step === null ? null : stepKindOfDefinition(node.step.definition.kind);
}
