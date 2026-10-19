import { createContext, useContext } from "react";

/**
 * What a node's controls do, given by the view that draws the graph: React Flow passes
 * nodes only their data, so the callbacks travel by context.
 */
export interface GraphActions {
  /** Open or close an expandable node in place. */
  readonly toggle: (nodeId: string) => void;
  /**
   * In a Thread: the address of the latest entry of a step (its flattened key), or `null`
   * while it has none. The function is `null` outside a Thread.
   */
  readonly stepLinkInThread: ((progressKey: string) => string | null) | null;
}

export const GraphActionsContext = createContext<GraphActions | null>(null);

export function useGraphActions(): GraphActions {
  const actions = useContext(GraphActionsContext);
  if (actions === null) {
    throw new Error("useGraphActions needs a GraphActionsContext provider");
  }
  return actions;
}
