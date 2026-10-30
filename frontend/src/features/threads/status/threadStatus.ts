import type { ThreadEntry, ThreadStateMessage } from "../../../api/threads/liveMessages";
import type { StepProgressState, ThreadOverview, ThreadState, ThreadSummary, TurnState } from "../../../api/threads/threadDecoders";
import { isTurnOpen } from "../composer/answeringState";

/**
 * One status per Thread, as the Thread list and the page header show it (FR-UI-3; T3 Code's
 * Thread list shows one badge per Thread, `pingdotgg/t3code`). The states T3 Code also has
 * carry its names (F54): Working, Pending approval (a tool waits for the host PC's owner,
 * TR-B1-01), Input (a person's answer is awaited), Failed; Waiting (the host's PC has no free
 * slot for the turn yet, X-2), Live, Saved and Closed are DMW's own. Folded from the overview and what arrived live; pure, so the
 * order of precedence is tested in one place.
 */
export type ThreadDisplayStatus = "closed" | "working" | "waiting" | "approval" | "input" | "failed" | "live" | "saved";

export const THREAD_DISPLAY_STATUSES: readonly ThreadDisplayStatus[] = ["closed", "working", "waiting", "approval", "input", "failed", "live", "saved"];

export interface ThreadStatusFacts {
  readonly state: ThreadState;
  readonly openTurnState: TurnState | null | undefined;
  /** The open turn waits for its tool's approval on the host's PC (TR-B1-01). */
  readonly openTurnAwaitsApproval: boolean;
  /** The open turn waits for a free slot on the host's PC, and starts by itself once one is free (X-2). */
  readonly openTurnWaitsForSlot: boolean;
  readonly openHumanStepEntry: number | null;
  readonly lastTurnFailed: boolean;
  /** A step of the Workflow failed. */
  readonly stepFailed: boolean;
}

/** The facts a Thread's page holds, with its Workflow progress per step key. */
export interface ThreadPageFacts extends ThreadStatusFacts {
  readonly workflowProgress: Readonly<Record<string, StepProgressState>>;
  /** The step the host runs the Workflow to (F100); `null` when no run to a step goes on. */
  readonly workflowRunTo: string | null;
}

/**
 * Closed wins; then a tool waiting for its approval to run, live or saved (TR-B1-01); then a
 * turn waiting for a free slot on the host's PC (X-2), which no agent works on yet; then an
 * agent at work (only a live Thread runs turns); then a human step waiting for an answer; then
 * a failure the user should look at; else live or saved.
 */
export function threadDisplayStatus(facts: ThreadStatusFacts): ThreadDisplayStatus {
  if (facts.state === "closed") {
    return "closed";
  }
  // A tool waiting for its approval waits in a saved Thread too, until its connector is back.
  if (isTurnOpen(facts.openTurnState) && facts.openTurnAwaitsApproval) {
    return "approval";
  }
  if (facts.state === "live" && isTurnOpen(facts.openTurnState)) {
    return facts.openTurnWaitsForSlot ? "waiting" : "working";
  }
  if (facts.openHumanStepEntry !== null) {
    return "input";
  }
  if (facts.lastTurnFailed || facts.stepFailed) {
    return "failed";
  }
  return facts.state;
}

/** The facts from the overview, updated by the live state and the entries held. */
export function threadStatusFacts(
  overview: ThreadOverview,
  liveState: ThreadStateMessage | null,
  entries: readonly ThreadEntry[],
): ThreadPageFacts {
  const openTurn = liveState === null ? overview.openTurn : liveState.open_turn;
  const workflowProgress = liveState?.workflow_progress ?? overview.workflowProgress;
  const awaitsApproval = liveState === null ? overview.openTurn?.awaitingApproval : liveState.open_turn?.awaiting_approval;
  const slotSince = liveState === null ? overview.openTurn?.waitingForSlotSince : liveState.open_turn?.waiting_for_slot_since;
  return {
    state: liveState?.state ?? overview.state,
    openTurnState: openTurn === null ? undefined : openTurn.state,
    openTurnAwaitsApproval: awaitsApproval === true,
    openTurnWaitsForSlot: slotSince != null,
    openHumanStepEntry: openHumanStepEntry(overview.openHumanStepEntry, entries),
    lastTurnFailed: lastTurnFailed(entries),
    stepFailed: Object.values(workflowProgress).includes("failed"),
    workflowProgress,
    workflowRunTo: liveState === null ? overview.workflowRunTo : (liveState.workflow_run_to ?? null),
  };
}

/** The facts of a Thread list line, which the server keeps current (Q-61). */
export function listedStatusFacts(summary: ThreadSummary): ThreadStatusFacts {
  return {
    state: summary.state,
    openTurnState: summary.openTurn === null ? undefined : summary.openTurn.state,
    openTurnAwaitsApproval: summary.awaitingApprovals.length > 0 || summary.openTurn?.awaitingApproval === true,
    openTurnWaitsForSlot: summary.openTurn?.waitingForSlotSince != null,
    openHumanStepEntry: summary.openHumanStepEntry,
    lastTurnFailed: summary.lastTurnFailed,
    stepFailed: summary.workflowStepFailed,
  };
}

/**
 * The human step waiting for an answer, folded over entries in log order from what the
 * overview said: a request opens it; an answer to it, skipping its step, or a rerun of an
 * earlier step that supersedes it (RF-03) closes it.
 */
export function openHumanStepEntry(fromOverview: number | null, entries: readonly ThreadEntry[]): number | null {
  let open = fromOverview;
  let openStepKey: string | null = null;
  for (const entry of entries) {
    const payload = entry.payload;
    if (payload.kind === "human_step_requested") {
      open = entry.number;
      openStepKey = payload.step_key;
    } else if (payload.kind === "human_input" && payload.answers_entry === open && payload.review?.decision !== "approve") {
      // One curator's approval leaves the review step waiting for the others (ADR-0026 D2,
      // as the server's fold reads it: `ChangeSetReviewAnswer.settles_step`).
      open = null;
    } else if (open !== null && supersededBy(payload) === open) {
      open = null;
    } else if (payload.kind === "workflow_event" && open !== null && (payload.event === "left" || (payload.event === "skipped" && payload.step_key === openStepKey))) {
      open = null;
    }
  }
  return open;
}

/** The human step requests among `entries` that a rerun superseded: it showed an older output (RF-03). */
export function supersededRequests(entries: readonly ThreadEntry[]): ReadonlySet<number> {
  const superseded = new Set<number>();
  for (const { payload } of entries) {
    const withdrawn = supersededBy(payload);
    if (withdrawn !== null) {
      superseded.add(withdrawn);
    }
  }
  return superseded;
}

/** The waiting human step request a rerun's request entry withdraws, if any. */
function supersededBy(payload: ThreadEntry["payload"]): number | null {
  return (payload.kind === "turn_requested" || payload.kind === "tool_turn_requested") && payload.supersedes != null ? payload.supersedes : null;
}

/** Whether the latest finished turn failed and nothing was requested since. */
export function lastTurnFailed(entries: readonly ThreadEntry[]): boolean {
  for (let index = entries.length - 1; index >= 0; index -= 1) {
    const payload = entries[index]?.payload;
    if (payload?.kind === "turn_requested" || payload?.kind === "tool_turn_requested") {
      return false;
    }
    if (payload?.kind === "turn_finished" || payload?.kind === "tool_turn_finished") {
      return payload.outcome === "failed";
    }
  }
  return false;
}
