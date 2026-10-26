import { createContext, useContext } from "react";
import type { AgentSubject } from "../../processAuthoring/agent/agentSubject";

/**
 * What a node's controls do, given by the view that draws the graph: React Flow passes
 * nodes only their data, so the callbacks travel by context.
 */
export interface GraphActions {
  /** Open or close an expandable node in place: its own steps drawn inside it. */
  readonly toggle: (nodeId: string) => void;
  /** Open or close a card's settings, on the card. */
  readonly toggleCard: (nodeId: string) => void;
  /**
   * In a Thread: the address of the latest entry of a step (its flattened key), or `null`
   * while it has none. The function is `null` outside a Thread.
   */
  readonly stepLinkInThread: ((progressKey: string) => string | null) | null;
  /** Starts the process assistant on an item; `null` without a project to ask in. */
  readonly askAgent: ((subject: AgentSubject) => void) | null;
}

const doNothing = () => undefined;

/**
 * Without a provider, as in the editor, nothing opens in place: the editor's inspector
 * holds a step's settings, and its graph shows the Workflow's own level only.
 */
export const GraphActionsContext = createContext<GraphActions>({ toggle: doNothing, toggleCard: doNothing, stepLinkInThread: null, askAgent: null });

export function useGraphActions(): GraphActions {
  return useContext(GraphActionsContext);
}
