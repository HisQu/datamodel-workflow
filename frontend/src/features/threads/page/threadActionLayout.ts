import type { StepProgressState, ThreadState } from "../../../api/threads/threadDecoders";

/**
 * Which of a Thread's actions the header offers, and at what weight (design review item 2):
 * one primary action for the Thread's state, Fork beside it, and the rest in a "More" menu.
 * Pure, so each state's primary action is tested in one place.
 */

/** Actions that can lead the header. */
export type ThreadPrimaryAction =
  | { readonly kind: "reopen" }
  | { readonly kind: "goLive" }
  /** Go to the human step that waits for an answer. */
  | { readonly kind: "answerHumanStep"; readonly entry: number }
  /** Run the Workflow's next due step. */
  | { readonly kind: "runStep"; readonly stepKey: string };

/** Actions of the "More" menu, in the order shown. */
export type ThreadMenuAction = "goLive" | "changeAgent" | "goOffline" | "handOff" | "saveAsWorkflow" | "runOnManyDocuments" | "close" | "reopen";

export interface ThreadActionFacts {
  readonly state: ThreadState;
  readonly viewerIsHost: boolean;
  /** The viewer may append now (T-8). */
  readonly mayWrite: boolean;
  /** The agent or a tool works on a turn. */
  readonly turnOpen: boolean;
  readonly openHumanStepEntry: number | null;
  /** `null` for a Thread without a Workflow, or one that left it. */
  readonly followedWorkflowProgress: Readonly<Record<string, StepProgressState>> | null;
  readonly mayFork: boolean;
  readonly maySaveAsWorkflow: boolean;
  /** The host can run this Thread's setup on many documents (UC-8). */
  readonly mayRunOnManyDocuments: boolean;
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

/**
 * Closed: the host reopens. While a turn runs, nothing leads. Then a human step waiting
 * for an answer; then a saved Thread's host goes live; then the next due step runs.
 */
function primaryAction(facts: ThreadActionFacts): ThreadPrimaryAction | null {
  if (facts.state === "closed") {
    return facts.viewerIsHost ? { kind: "reopen" } : null;
  }
  if (facts.turnOpen) {
    return null;
  }
  if (facts.openHumanStepEntry !== null && facts.mayWrite) {
    return { kind: "answerHumanStep", entry: facts.openHumanStepEntry };
  }
  if (facts.state === "saved" && facts.viewerIsHost) {
    return { kind: "goLive" };
  }
  const nextStep = facts.mayWrite && facts.followedWorkflowProgress !== null ? nextDueStep(facts.followedWorkflowProgress) : null;
  return nextStep === null ? null : { kind: "runStep", stepKey: nextStep };
}

function menuActions(facts: ThreadActionFacts): ThreadMenuAction[] {
  const host = facts.viewerIsHost;
  const open = facts.state !== "closed";
  const actions: [ThreadMenuAction, boolean][] = [
    ["goLive", host && facts.state === "saved"],
    ["changeAgent", host && facts.state === "live"],
    ["goOffline", host && facts.state === "live"],
    ["handOff", host && open],
    ["saveAsWorkflow", facts.maySaveAsWorkflow],
    ["runOnManyDocuments", facts.mayRunOnManyDocuments],
    ["close", host && open],
    ["reopen", host && !open],
  ];
  return actions.filter(([, offered]) => offered).map(([action]) => action);
}

/** The first step, in the Workflow's order, that is due. */
export function nextDueStep(progress: Readonly<Record<string, StepProgressState>>): string | null {
  return Object.entries(progress).find(([, state]) => state === "due")?.[0] ?? null;
}
