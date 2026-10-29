import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { itemIdOf } from "../../../api/content/processDefinitions";
import { RunsWithOpenerContext, useRunsWithOpenerSlot } from "../llmChoice/runsWithOpener";
import { useTranslation } from "react-i18next";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useOpenedProject } from "../../../projects/useOpenedProject";
import Composer from "../composer/Composer";
import KeepAsMemory from "../../memories/keep/KeepAsMemory";
import ThreadMemories from "../../memories/ThreadMemories";
import { agentMemorySave } from "../../memories/agentSave";
import { memoryUnderReview } from "../../memories/memoryUnderReview";
import { useMemberNames } from "../data/useMemberNames";
import { nameOfStep, NO_STEP_NAMES, stepNamesOf, withEarlierNames } from "../data/stepNames";
import { useThreadOverview } from "../data/useThreadOverview";
import { useEarlierProcesses, useThreadProcess } from "../data/useThreadProcess";
import EntryLog from "../entries/EntryLog";
import { awaitedToolApproval } from "../entries/toolApproval";
import { useThreadLiveClient, useLiveThread } from "../live/threadLiveContext";
import { useThreadPreparation } from "../prepare";
import { appPaths } from "../../../shared/routing/appPaths";
import { parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import type { LiveThreadSnapshot } from "../live/threadLiveClient";
import { lastNumberOf } from "../live/threadLog";
import { supersededRequests, threadDisplayStatus, threadStatusFacts } from "../status/threadStatus";
import ThreadActions from "./ThreadActions";
import ThreadHeader from "./ThreadHeader";
import { ThreadContext, type OpenTurnView, type RunApprovals, type ThreadContextValue } from "./threadPageContext";
import { useStepRunner } from "./useStepRunner";
import WorkflowSteps from "./steps/WorkflowSteps";
import WorkflowAttach from "./switch/WorkflowAttach";
import { useThreadWorkflows } from "./switch/useWorkflowSwitch";
import { useStepFocus } from "./currentStep/useStepFocus";
import { useStepPlans } from "./currentStep/useStepPlans";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { useAcknowledgeWoke } from "../data/useThreadPlacements";

/** A Workflow left or completed has no current step. */
const NO_PROGRESS: Readonly<Record<string, never>> = {};

/** Entries read when a Thread opens; earlier ones on request. */
const INITIAL_ENTRIES = 100;

export interface ThreadViewProps {
  threadId: string;
  highlightedEntry: number | null;
  /** A host offer to answer, from the offer link. */
  hostOfferId: string | null;
}

/** One Thread: header, the live log, the Workflow's steps with the current one open (F33, F100), and the composer. */
export default function ThreadView(props: ThreadViewProps) {
  const { t } = useTranslation();
  const [startAfter, setStartAfter] = useState<number | null>(null);
  const live = useLiveThread(props.threadId, startAfter);
  const { state: overview, reload } = useThreadOverview(props.threadId, live);

  // Start following once the last number is known: recent entries, or from the cited one.
  if (startAfter === null && overview.status === "loaded") {
    const recent = Math.max(0, overview.value.lastEntryNumber - INITIAL_ENTRIES);
    setStartAfter(props.highlightedEntry === null ? recent : Math.min(recent, Math.max(0, props.highlightedEntry - 10)));
  }

  if (overview.status !== "loaded") return <LoadStatus state={overview} loadingLabel={t("threads.page.loading")} loadingClassName="py-10" onRetry={reload} failedClassName="p-4" />;
  return <LoadedThreadView {...props} overview={overview.value} live={live} />;
}

function LoadedThreadView({ threadId, highlightedEntry, hostOfferId, overview, live }: ThreadViewProps & { overview: ThreadOverview; live: LiveThreadSnapshot | undefined }) {
  const projects = useProjects();
  // The project menu names the Thread's project, not "Choose a project…".
  useOpenedProject(overview.projectId);
  const client = useThreadLiveClient();
  const people = useMemberNames(overview.projectId);
  useAcknowledgeWoke(overview.projectId, threadId);
  const preparation = useThreadPreparation();
  // The run reads its project items at the Thread's bound content version (F103).
  const commit = parseCollectionVersionRef(overview.bindings.content_version)?.commit ?? null;
  const process = useThreadProcess(overview.workflow, overview.projectId, commit);
  // The content version's Workflows: what a switch offers and how the log names them (F126).
  const { state: workflowListing } = useThreadWorkflows(overview.projectId, commit);
  const listing = workflowListing.status === "loaded" ? workflowListing.value : null;
  const workflowNameOf = useCallback(
    (reference: string) => {
      const item = itemIdOf(reference);
      return listing?.workflows.find((workflow) => itemIdOf(workflow.reference) === item)?.name ?? null;
    },
    [listing],
  );
  const loadedProcess = process.state.status === "loaded" ? process.state.value : null;
  const earlierWorkflows = useMemo(() => [...new Set(overview.departures.map((departure) => departure.workflow))], [overview.departures]);
  const earlierProcesses = useEarlierProcesses(earlierWorkflows, overview.projectId, commit);
  const stepNames = useMemo(
    () => withEarlierNames(loadedProcess === null ? NO_STEP_NAMES : stepNamesOf(loadedProcess), [...earlierProcesses.values()].map(stepNamesOf)),
    [loadedProcess, earlierProcesses],
  );
  const stepNameIn = useCallback(
    (workflow: string, stepKey: string) => {
      const found = workflow === overview.workflow ? loadedProcess : (earlierProcesses.get(workflow) ?? null);
      return found === null ? null : (stepNamesOf(found).byKey.get(stepKey) ?? null);
    },
    [overview.workflow, loadedProcess, earlierProcesses],
  );
  const entries = useMemo(() => live?.log.entries ?? [], [live?.log.entries]);
  // This Thread's log: Keep as memory reads only selections made in it (BA16-01).
  const log = useRef<HTMLDivElement>(null);
  const facts = threadStatusFacts(overview, live?.state ?? null, entries);
  // The current step's section, which entries bring into view: this Thread's own (ADR-0039).
  const currentStep = useRef<HTMLElement>(null);
  const lastEntryNumber = Math.max(overview.lastEntryNumber, live === undefined ? 0 : lastNumberOf(live.log));
  const viewerIsHost = people.currentUserId === overview.host;
  const runner = useStepRunner(threadId, lastEntryNumber);
  const mayFork = projects.selectedProjectId !== overview.projectId || chosenProjectPermits(projects, "propose_change");
  // A branch is prepared beside this Thread, so its history stays in view (SB-22, WA-11).
  const forkAt = (atEntry: number) => {
    preparation.prepare({ kind: "fork", projectId: overview.projectId, returnTo: appPaths.thread(threadId), threadId, atEntry });
  };
  const state = facts.state;
  const mayWrite = state === "live" || (state === "saved" && viewerIsHost);
  const liveOpenTurn = live?.state === null || live?.state === undefined ? undefined : live.state.open_turn;
  const progress = live?.progress ?? null;
  const workOf = (turnId: string) => (progress?.turnId === turnId ? progress.work : null);
  // Every open turn waiting for its tool's approval, with the request the host may answer here (TA-6).
  const awaiting = live?.state?.awaiting_approvals ?? overview.awaitingApprovals;
  const approvalOf = (turnId: string) => awaitedToolApproval(entries, threadId, turnId, window.location.origin, awaiting.find((wait) => wait.turn_id === turnId)?.pending_approval ?? null);
  const openTurnOf = (turnId: string, awaitingApproval: boolean, waitingForSlotSince: string | null) => ({
    work: workOf(turnId),
    awaitingApproval,
    waitingForSlotSince,
  });
  const openTurn: OpenTurnView | null =
    liveOpenTurn === undefined
      ? overview.openTurn === null ? null : { turnId: overview.openTurn.turnId, state: overview.openTurn.state, executor: overview.openTurn.executor, stepKey: overview.openTurn.stepKey, requestedAt: overview.openTurn.requestedAt, ...openTurnOf(overview.openTurn.turnId, overview.openTurn.awaitingApproval, overview.openTurn.waitingForSlotSince) }
      : liveOpenTurn === null ? null : { turnId: liveOpenTurn.turn_id, state: liveOpenTurn.state, executor: liveOpenTurn.executor, stepKey: liveOpenTurn.step_key, requestedAt: liveOpenTurn.requested_at, ...openTurnOf(liveOpenTurn.turn_id, liveOpenTurn.awaiting_approval === true, liveOpenTurn.waiting_for_slot_since ?? null) };
  const runApprovals: RunApprovals = new Map(
    awaiting.flatMap((wait) => {
      const approval = approvalOf(wait.turn_id);
      return approval === null ? [] : [[wait.turn_id, approval] as const];
    }),
  );
  const members = useMemo(() => people.members.map((member) => ({ userId: member.userId, displayName: member.displayName })), [people.members]);

  // A cited entry before the entries held: read earlier pages until it is there.
  const base = live?.log.base ?? 0;
  const loadingEarlier = live?.loadingEarlier ?? false;
  useEffect(() => {
    if (highlightedEntry !== null && live !== undefined && highlightedEntry <= base && !loadingEarlier) {
      void client.loadEarlier(threadId);
    }
  }, [client, threadId, highlightedEntry, base, loadingEarlier, live]);

  const superseded = useMemo(() => supersededRequests(entries), [entries]);
  // A memory an agent saves here shows in the Thread's memories at once (ADR-0031 D5).
  const memorySaves = useMemo(() => entries.filter((entry) => entry.payload.kind === "tool_call" && agentMemorySave(entry.payload) !== null).length, [entries]);
  const followsWorkflow = overview.workflow !== null;
  const plans = useStepPlans(threadId, lastEntryNumber, followsWorkflow);
  const focus = useStepFocus({
    process: loadedProcess,
    progress: overview.workflowActive && !overview.workflowCompleted ? facts.workflowProgress : NO_PROGRESS,
    entries,
    runningStep: openTurn?.stepKey ?? null,
    awaitsApproval: openTurn?.awaitingApproval === true,
    openHumanStepEntry: facts.openHumanStepEntry,
    plans,
  });
  const context: ThreadContextValue = {
    threadId,
    overview,
    nameOf: people.nameOf,
    currentUserId: people.currentUserId,
    viewerIsHost,
    highlightedEntry,
    addressedHostOffer: hostOfferId,
    onForkAt: mayFork ? forkAt : null,
    openHumanStepEntry: facts.openHumanStepEntry,
    requestInStep: followsWorkflow && focus.current?.state === "waitingForYou" ? (focus.waitingRequest?.number ?? null) : null,
    supersededRequests: superseded,
    mayWrite,
    openTurn,
    runApprovals,
    stepName: (stepKey, step = null) => nameOfStep(stepNames, stepKey, step),
    workflowName: loadedProcess?.workflow.name ?? null,
    workflowNameOf,
    stepNameIn,
    currentStep,
  };

  // The header's Runs-with row opens from the composer and problem entries of this view only (S12).
  const runsWithOpener = useRunsWithOpenerSlot();
  return (
    <ThreadContext.Provider value={context}>
      <RunsWithOpenerContext.Provider value={runsWithOpener}>
      <div className="flex min-h-full flex-col gap-4 pb-4">
        <ThreadHeader
          status={threadDisplayStatus(facts)}
          lastEntryNumber={lastEntryNumber}
          actions={<ThreadActions lastEntryNumber={lastEntryNumber} members={members} runner={runner} />}
        />
        <div ref={log} className="flex-1">
          <EntryLog threadId={threadId} live={live} highlightedEntry={highlightedEntry} />
        </div>
        {followsWorkflow ? (
          <WorkflowSteps focus={focus} progress={facts.workflowProgress} runTo={facts.workflowRunTo} runner={runner} listing={listing} lastEntryNumber={lastEntryNumber} />
        ) : (
          <WorkflowAttach listing={listing} lastEntryNumber={lastEntryNumber} />
        )}
        <ThreadMemories projectId={overview.projectId} threadId={threadId} revision={memorySaves} reviewedHere={memoryUnderReview(entries, facts.openHumanStepEntry, facts.state === "closed")} />
        <KeepAsMemory projectId={overview.projectId} threadId={threadId} entries={entries} log={log} />
        {/* Opaque, so the steps scrolled under the message box don't show around it (TR-B1-04). */}
        <div className="sticky bottom-0 z-10 bg-[var(--app-bg)] pt-2 pb-2">
          <Composer
            facts={{
              threadState: state,
              viewerIsHost,
              servesParticipants: overview.servesParticipants,
              connectorAttached: (live?.state?.attached_connector ?? overview.attachedConnector) !== null,
              connectorOnline: live?.state?.connector_online ?? overview.connectorOnline,
              routeChosen: overview.settings.route !== null,
              openTurnState: openTurn === null ? undefined : openTurn.state,
              openTurnAwaitsApproval: openTurn?.awaitingApproval === true,
              openTurnWaitsForSlot: openTurn !== null && openTurn.waitingForSlotSince !== null,
            }}
            onFork={() => { forkAt(lastEntryNumber); }}
          />
        </div>
      </div>
      </RunsWithOpenerContext.Provider>
    </ThreadContext.Provider>
  );
}
