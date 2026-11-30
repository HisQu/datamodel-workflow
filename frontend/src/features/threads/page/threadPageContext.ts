import { createContext, useContext, type RefObject } from "react";
import type { WorkflowInputSummary } from "../../../api/content/workflowsApi";
import type { StepDisplayState } from "../../../api/threads/liveMessages";
import type { ThreadOverview, ThreadSummary, TurnExecutor, TurnState } from "../../../api/threads/threadDecoders";
import type { ChangeSetOutput } from "../entries/changeSetReviews";
import type { DeclaredStepInput } from "../entries/startInputs";
import type { ToolApproval } from "../entries/toolApproval";
import type { LogFollowPlace } from "../entries/logFollow";
import type { TurnProgressMap, WorkProgress } from "../live/turnProgress";

/** The open turn, from the live state (or the overview before it). */
export interface OpenTurnView {
  readonly turnId: string;
  /** `null` while the server writes the turn's record. */
  readonly state: TurnState | null;
  /** Who runs it: the agent, or a tool (no agent works on a tool step). */
  readonly executor: TurnExecutor;
  /** The server runs it (a built-in tool, P-3): no PC is part of it, also once the server claimed it. */
  readonly runsOnServer: boolean;
  readonly stepKey: string | null;
  /** When it was requested: what its elapsed time counts from. */
  readonly requestedAt: string;
  /** A tool's latest count of its work, from the live progress; `null` before or without one. */
  readonly work: WorkProgress | null;
  /** The bytes of the local model fetched for the tool's run so far, before its work starts (V-4); `null` without a fetch. */
  readonly modelBytes: number | null;
  /** What it shows, as module C decides by its one turn rule (WD-4 L-2a, D2-6): an approval, the host offline, a slot, queued or running. */
  readonly displayState: StepDisplayState;
  /** The host's PC has had no free slot for it since then (X-2); `null` while it doesn't wait for one. */
  readonly waitingForSlotSince: string | null;
}

/** Every tool turn waiting for approval, including an agent's `run_tool` calls, by turn ID (TA-6, RL-1). */
export type RunApprovals = ReadonlyMap<string, ToolApproval>;

/** What every entry of a shown Thread needs to know about it and about the viewer. */
export interface ThreadContextValue {
  readonly threadId: string;
  readonly overview: ThreadOverview;
  readonly nameOf: (userId: string) => string;
  readonly currentUserId: string | null;
  readonly viewerIsHost: boolean;
  /** The entry the address names (`#12`), highlighted. */
  readonly highlightedEntry: number | null;
  /** Where the log's following keeps the view (`logFollowPlace`): a waiting step opens in view only while it holds it. */
  readonly logFollow: LogFollowPlace;
  /** The host offer the address names (the link the host sent): its panel is open (OW-09). */
  readonly addressedHostOffer: string | null;
  /** Fork at an entry; `null` when the viewer may not fork in this project. */
  readonly onForkAt: ((entryNumber: number) => void) | null;
  /** The Run's forks, read once per page (`useThreadForks`); `null` while unknown. */
  readonly forks: readonly ThreadSummary[] | null;
  /** The human step waiting for an answer. */
  readonly openHumanStepEntry: number | null;
  /**
   * The request the current step shows with its inputs, where it is answered (F104): its
   * entry in the log doesn't show them a second time. `null` while the step card shows none.
   */
  readonly requestInStep: number | null;
  /** The entries whose outputs that request reads, which the current step shows: the log points there instead (F104). */
  readonly outputsInStep: ReadonlySet<number>;
  /** Human step requests a newer output superseded: asked again, answers settle nothing. */
  readonly supersededRequests: ReadonlySet<number>;
  readonly openTurn: OpenTurnView | null;
  /** The turns open now, as module C says (W-22): the open turn and its agent's tool runs, each with C's display state (D2-6). */
  readonly openRuns: ReadonlyMap<string, StepDisplayState>;
  /** Each open turn's live progress, by turn ID: what a tool block's own line shows while its run works (R3-2). */
  readonly turnProgress: TurnProgressMap;
  readonly runApprovals: RunApprovals;
  /** A step's name from the Thread's Workflow; the key while it isn't known. */
  readonly stepName: (stepKey: string | null, step?: string | null) => string;
  /** The Workflow's name, once read; `null` before or without one. */
  readonly workflowName: string | null;
  /** A Workflow version's name among the Thread's content version's Workflows, by item; `null` while unknown (F126). */
  readonly workflowNameOf: (reference: string) => string | null;
  /** A Workflow version's declared inputs, labels in the reader's language, by item; `null` while unknown. */
  readonly workflowInputsOf: (reference: string) => readonly WorkflowInputSummary[] | null;
  /** A step's own input by its destination `<step>.<input>`, as the step declares it, in the Workflow version shown; `null` while unknown or another version. */
  readonly stepInputIn: (workflow: string, destination: string) => DeclaredStepInput | null;
  /** The entry of the person step that reviews a change set, among the entries held; `null` while none does. */
  readonly changeSetReviewAt: (changeSetId: string) => number | null;
  /** The newest step output that made a change set, among the entries held; `null` while none did. */
  readonly changeSetOutputAt: (changeSetId: string) => ChangeSetOutput | null;
  /** A step's name by its key in one of the Workflows the Thread follows or followed (F126); `null` while unknown. */
  readonly stepNameIn: (workflow: string, stepKey: string) => string | null;
  /** The current step's section: what "Answer in the current step" brings into view (OW-08). */
  readonly currentStep: RefObject<HTMLElement | null>;
  /** Bring the Run's message box back while a review collapses it (`useReviewComposer`), as a correction does (#255). */
  readonly showComposer: (by: "correction") => void;
}

export const ThreadContext = createContext<ThreadContextValue | null>(null);

export function useThreadContext(): ThreadContextValue {
  const value = useContext(ThreadContext);
  if (value === null) {
    throw new Error("useThreadContext must be used inside a Thread view.");
  }
  return value;
}
