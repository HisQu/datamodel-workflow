import type { ThreadState } from "../../../api/threads/threadDecoders";

/**
 * Which of a Thread's actions the header offers, all on one row beside where it runs (F67:
 * nothing crucial hidden under More). Running a step and answering a person step belong to
 * the current step (F33); where it runs and on which agent, to the hosting line (F55). Going
 * offline is not the Thread's to own, every message is a request to the agent (F70), and a Thread
 * is put away by settling it in the list (F69). Pure, so each state's actions are tested in
 * one place.
 */

/** The header's actions, in the order shown. */
export type ThreadAction = "reopen" | "fork" | "saveAsWorkflow" | "runOnManyDocuments" | "handOff" | "leaveWorkflow" | "resumeWorkflow";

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
}

export interface ThreadActionLayout {
  readonly actions: readonly ThreadAction[];
  /** The one action shown as primary: Reopen for a closed Thread's host; Fork for a viewer who can't write. */
  readonly leading: ThreadAction | null;
}

export function threadActionLayout(facts: ThreadActionFacts): ThreadActionLayout {
  const host = facts.viewerIsHost;
  const open = facts.state !== "closed";
  const offered: [ThreadAction, boolean][] = [
    // A Thread closed before F69 can still be reopened by its host.
    ["reopen", host && !open],
    ["fork", facts.mayFork],
    ["saveAsWorkflow", facts.maySaveAsWorkflow],
    ["runOnManyDocuments", facts.mayRunOnManyDocuments],
    ["handOff", host && open],
    ["leaveWorkflow", host && open && facts.workflow === "active"],
    ["resumeWorkflow", host && open && facts.workflow === "left"],
  ];
  const actions = offered.filter(([, shown]) => shown).map(([action]) => action);
  const leading = actions.includes("reopen") ? "reopen" : actions.includes("fork") && !facts.mayWrite ? "fork" : null;
  return { actions, leading };
}
