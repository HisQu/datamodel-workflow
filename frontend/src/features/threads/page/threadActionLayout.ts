import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { ThreadState } from "../../../api/threads/threadDecoders";

/**
 * Which of a Thread's actions the header offers, and at what weight (design review item 2):
 * one primary action for the Thread's state, Fork beside it, and the rest in a "More" menu.
 * Running a step and answering a person step belong to the current step, in its own place
 * (F33). Pure, so each state's primary action is tested in one place.
 */

/** Actions that can lead the header. Running the Thread is its hosting line's (F55). */
export type ThreadPrimaryAction = { readonly kind: "reopen" };

/** Actions of the "More" menu, in the order shown. */
export type ThreadMenuAction =
  | "leaveWorkflow"
  | "resumeWorkflow"
  | "answerEveryMessage"
  | "answerWhenAddressed"
  | "goOffline"
  | "handOff"
  | "saveAsWorkflow"
  | "runOnManyDocuments"
  | "close"
  | "reopen";

/** Where the Thread is with its Workflow: none, following it, left it, or done with it. */
export type WorkflowPresence = "none" | "active" | "left" | "completed";

export interface ThreadActionFacts {
  readonly state: ThreadState;
  readonly viewerIsHost: boolean;
  /** The viewer may append now (T-8). */
  readonly mayWrite: boolean;
  readonly mayFork: boolean;
  readonly maySaveAsWorkflow: boolean;
  /** The host can run this Thread's setup on many documents (UC-8). */
  readonly mayRunOnManyDocuments: boolean;
  readonly workflow: WorkflowPresence;
  readonly answeringPolicy: ThreadSettings["answering_policy"];
}

export interface ThreadActionLayout {
  readonly primary: ThreadPrimaryAction | null;
  /** Fork is how a viewer who can't write carries on: it leads when nothing else does. */
  readonly forkLeads: boolean;
  readonly menu: readonly ThreadMenuAction[];
}

export function threadActionLayout(facts: ThreadActionFacts): ThreadActionLayout {
  const primary = primaryAction(facts);
  const menu = menuActions(facts).filter((action) => action !== primary?.kind);
  return { primary, forkLeads: primary === null && facts.mayFork && !facts.mayWrite, menu };
}

/** Closed: the host reopens. Otherwise nothing leads: the hosting line runs the Thread (F55). */
function primaryAction(facts: ThreadActionFacts): ThreadPrimaryAction | null {
  return facts.state === "closed" && facts.viewerIsHost ? { kind: "reopen" } : null;
}

function menuActions(facts: ThreadActionFacts): ThreadMenuAction[] {
  const host = facts.viewerIsHost;
  const open = facts.state !== "closed";
  // Leaving the Workflow and when the agent answers are the host's settings of the Thread (F56).
  const actions: [ThreadMenuAction, boolean][] = [
    ["leaveWorkflow", host && open && facts.workflow === "active"],
    ["resumeWorkflow", host && open && facts.workflow === "left"],
    ["answerEveryMessage", host && open && facts.answeringPolicy === "addressed_or_step_due"],
    ["answerWhenAddressed", host && open && facts.answeringPolicy === "every_message"],
    ["goOffline", host && facts.state === "live"],
    ["handOff", host && open],
    ["saveAsWorkflow", facts.maySaveAsWorkflow],
    ["runOnManyDocuments", facts.mayRunOnManyDocuments],
    ["close", host && open],
    ["reopen", host && !open],
  ];
  return actions.filter(([, offered]) => offered).map(([action]) => action);
}
