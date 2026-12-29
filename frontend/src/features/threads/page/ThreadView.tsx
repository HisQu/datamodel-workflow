import { actionDecision, allows } from "./viewerActions";
import { useCallback, useEffect, useEffectEvent, useMemo, useRef, useState, type CSSProperties } from "react";
import { itemIdOf } from "../../../api/content/processDefinitions";
import RunDefaultRouteProvider from "../llmChoice/RunDefaultRouteProvider";
import { useTranslation } from "react-i18next";
import { Navigate } from "react-router";
import { stepProgressOf, type ThreadOverview } from "../../../api/threads/threadDecoders";
import { isProblemWithCode } from "../../../errors/uiError";
import Composer from "../composer/Composer";
import WithoutAgent from "./WithoutAgent";
import KeepAsMemory from "../../memories/keep/KeepAsMemory";
import ThreadMemories from "../../memories/ThreadMemories";
import { agentMemorySave } from "../../memories/agentSave";
import { memoryUnderReview } from "../../memories/memoryUnderReview";
import { useMemberNames } from "../../../projects/members/useMemberNames";
import { nameOfStep, NO_STEP_NAMES, stepNamesOf, withEarlierNames } from "../data/stepNames";
import { useThreadOverview } from "../data/useThreadOverview";
import { useEarlierProcesses, useThreadProcess } from "../data/useThreadProcess";
import EntryLog from "../entries/EntryLog";
import { changeSetOutputs, changeSetReviews } from "../entries/changeSetReviews";
import { startInputsDeclared } from "../entries/startInputs";
import { awaitedToolApproval } from "../entries/toolApproval";
import { useLiveEntries, useLiveRunFacts, useThreadLiveClient, useWatchThread } from "../live/threadLiveContext";
import { useThreadPreparation } from "../prepare";
import { appPaths } from "../../../shared/routing/appPaths";
import { usePaneSidebar } from "../../../shell/workspace";
import { parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import type { StepDetail } from "../../../api/threads/liveMessages";
import { lastNumberOf } from "../live/threadLog";
import { hostOfferAddressed } from "../hosting/incomingHostOffers";
import ThreadActions from "./ThreadActions";
import ThreadHeader from "./ThreadHeader";
import { useThreadForks } from "./threadForks";
import { ThreadContext, type OpenTurnView, type RunApprovals, type ThreadContextValue } from "./threadPageContext";
import { useStepRunner } from "./useStepRunner";
import { RUN_MARGINS_COLUMNS, RUN_MARGINS_GAP, RunMarginsContext, RunMarginsRequestContext, useElementHeight, useRunMarginsRoom, useScrollPaneHeight } from "./runMargins";
import WorkflowSteps from "./steps/WorkflowSteps";
import WorkflowAttach from "./switch/WorkflowAttach";
import { useThreadWorkflows } from "./switch/useWorkflowSwitch";
import { stepOfDestination } from "./switch/switchWords";
import { inputLabel } from "../../processAuthoring";
import { useStepFocus } from "./currentStep/useStepFocus";
import { logFollowPlace } from "./currentStep/stepFocus";
import { useReviewComposer } from "./currentStep/reviewComposer";
import IconButton from "../../../ui/buttons/IconButton";
import DropdownChevron from "../../../ui/overlays/DropdownChevron";
import { useStepPlans } from "./currentStep/useStepPlans";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { useAcknowledgeWoke } from "../data/useThreadPlacements";

/** Entries read when a Thread opens; earlier ones on request. */
const INITIAL_ENTRIES = 100;
const NO_ATTEMPTS: readonly StepDetail[] = [];
const NO_WAITS: NonNullable<ThreadOverview["projection"]["waits"]> = [];

export interface ThreadViewProps {
  threadId: string;
  highlightedEntry: number | null;
  /** This navigation to the address, new each time a link is followed, also to the same address (F164). */
  addressKey: string;
  /** A host offer to answer, from the offer link. */
  hostOfferId: string | null;
}

/** One Thread: header, the live log, the Workflow's steps with the current one open (F33, F100), and the composer. */
export default function ThreadView(props: ThreadViewProps) {
  const { t } = useTranslation();
  const [startAfter, setStartAfter] = useState<number | null>(null);
  useWatchThread(props.threadId, startAfter);
  const { state: overview, reload } = useThreadOverview(props.threadId, useLiveRunFacts(props.threadId));

  // Start following once the last number is known: recent entries, or from the cited one.
  if (startAfter === null && overview.status === "loaded") {
    const recent = Math.max(0, overview.value.lastEntryNumber - INITIAL_ENTRIES);
    setStartAfter(props.highlightedEntry === null ? recent : Math.min(recent, Math.max(0, props.highlightedEntry - 10)));
  }

  // A Run that is gone, removed here or in another tab, has no page: the Runs list (Johannes, 4 Nov 23:01). One whose
  // start is still being written answers "not found" too, marked `starting`: it stays, to try again.
  if (overview.status === "failed" && isProblemWithCode(overview.error, "resource_not_found") && overview.error.kind === "problem" && overview.error.problem.details["starting"] !== true) return <ToRunsList hostOfferId={props.hostOfferId} />;
  if (overview.status !== "loaded") return <LoadStatus state={overview} loadingLabel={t("threads.page.loading")} loadingClassName="py-10" onRetry={reload} failedClassName="p-4" />;
  return <LoadedThreadView {...props} overview={overview.value} />;
}

/** The Runs list in place of a Run's page; from an offer's link with the sidebar open, on that offer. */
function ToRunsList({ hostOfferId }: { hostOfferId: string | null }) {
  const sidebar = usePaneSidebar();
  const openSidebar = useEffectEvent(() => sidebar?.open());
  useEffect(() => {
    if (hostOfferId === null) return;
    openSidebar();
    hostOfferAddressed(hostOfferId);
  }, [hostOfferId]);
  return <Navigate to={appPaths.threads()} replace />;
}

/** The Run page reads the live entries and run facts, never a turn's progress: progress renders only its own rows (M4 P3). */
function LoadedThreadView({ threadId, highlightedEntry, addressKey, hostOfferId, overview }: ThreadViewProps & { overview: ThreadOverview }) {
  // Step names and input labels in the reader's language.
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage;
  const client = useThreadLiveClient();
  const live = useLiveEntries(threadId);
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
  // Its declared inputs with their labels, as the start form showed them: the start's text inputs in the log (15:36).
  const workflowInputsOf = useCallback((reference: string) => startInputsDeclared(listing?.workflows ?? null, reference), [listing]);
  const loadedProcess = process.state.status === "loaded" ? process.state.value : null;
  const earlierWorkflows = useMemo(() => [...new Set(overview.departures.map((departure) => departure.workflow))], [overview.departures]);
  const earlierProcesses = useEarlierProcesses(earlierWorkflows, overview.projectId, commit);
  const stepNames = useMemo(
    () => withEarlierNames(loadedProcess === null ? NO_STEP_NAMES : stepNamesOf(loadedProcess, language), [...earlierProcesses.values()].map((earlier) => stepNamesOf(earlier, language))),
    [loadedProcess, earlierProcesses, language],
  );
  const stepNameIn = useCallback(
    (workflow: string, stepKey: string) => {
      const found = workflow === overview.workflow ? loadedProcess : (earlierProcesses.get(workflow) ?? null);
      return found === null ? null : (stepNamesOf(found, language).byKey.get(stepKey) ?? null);
    },
    [overview.workflow, loadedProcess, earlierProcesses, language],
  );
  const entries = useMemo(() => live?.log.entries ?? [], [live?.log.entries]);
  // This Thread's log: Keep as memory reads only selections made in it (BA16-01).
  const log = useRef<HTMLDivElement>(null);
  // Module C's status of the Thread now (W-22): the overview holds the newer facts of its read and the live state.
  const { projection, detail } = overview;
  const waits = projection.waits ?? NO_WAITS;
  const openHumanStepEntry = projection.open_human_step?.request_entry ?? null;
  // The current step's section, which entries bring into view: this Thread's own (ADR-0039).
  const currentStep = useRef<HTMLElement>(null);
  const lastEntryNumber = Math.max(overview.lastEntryNumber, live === undefined ? 0 : lastNumberOf(live.log));
  const viewerIsHost = people.currentUserId === overview.host;
  const runner = useStepRunner(threadId, lastEntryNumber);
  const mayFork = allows(overview.viewer, "fork");
  const forks = useThreadForks(threadId);
  // A branch is prepared beside this Thread, so its history stays in view (SB-22, WA-11).
  const forkAt = useCallback((atEntry: number) => {
    preparation.prepare({ kind: "fork", projectId: overview.projectId, returnTo: appPaths.thread(threadId), threadId, atEntry });
  }, [preparation, overview.projectId, threadId]);
  const state = overview.state;
  const shownTurn = detail.open_turn ?? null;
  const openTurn = useMemo((): OpenTurnView | null => {
    if (shownTurn === null) return null;
    const slotWait = waits.find((wait) => wait.kind === "slot" && wait.turn_id === shownTurn.turn_id);
    return {
      turnId: shownTurn.turn_id,
      state: shownTurn.state,
      executor: shownTurn.executor,
      runsOnServer: shownTurn.runs_on_server,
      stepKey: shownTurn.step_key,
      requestedAt: shownTurn.requested_at,
      displayState: shownTurn.display_state,
      waitingForSlotSince: slotWait?.since ?? null,
    };
  }, [shownTurn, waits]);
  // Every turn waiting for its tool's approval, with the request the host may answer here (TA-6).
  const runApprovals: RunApprovals = useMemo(() => new Map(
    waits.flatMap((wait) => {
      const approval = wait.kind === "approval" ? awaitedToolApproval(wait, threadId, window.location.origin) : null;
      return approval === null ? [] : [[wait.turn_id, approval] as const];
    }),
  ), [waits, threadId]);
  const openRuns = useMemo(
    () => new Map([...(detail.open_runs ?? []).map((run) => [run.turn_id, run.display_state] as const), ...(shownTurn === null ? [] : [[shownTurn.turn_id, shownTurn.display_state] as const])]),
    [detail.open_runs, shownTurn],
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

  const superseded = useMemo(() => new Set(detail.superseded_requests ?? []), [detail.superseded_requests]);
  // A memory an agent saves here shows in the Thread's memories at once (ADR-0031 D5).
  const memorySaves = useMemo(() => entries.filter((entry) => entry.payload.kind === "tool_call" && agentMemorySave(entry.payload) !== null).length, [entries]);
  const followsWorkflow = overview.workflow !== null;
  const plans = useStepPlans(threadId, detail.plan_revision ?? null, followsWorkflow);
  const workflowProgress = useMemo(() => stepProgressOf(detail), [detail]);
  const order = useMemo(() => Object.keys(workflowProgress), [workflowProgress]);
  // Module C names the step the Run is at, and none once its Workflow was left or completed (W-22).
  const focus = useStepFocus({ threadId, process: loadedProcess, order, current: projection.current_step ?? null, attempts: detail.steps ?? NO_ATTEMPTS, entries, openHumanStepEntry, plans });
  // A later step's own input the start form asked, by that step's declaration in the Workflow version shown (the 16:32
  // list, item 2): the start message shows what a person wrote there.
  const stepInputIn = useCallback(
    (workflow: string, destination: string) => {
      if (loadedProcess?.workflow.reference !== workflow) return null;
      const stepKey = stepOfDestination(destination);
      const name = destination.slice(stepKey.length + 1);
      const definition = focus.steps.get(stepKey)?.step?.definition;
      const declared = definition?.declared_inputs?.find((input) => input.name === name);
      return definition === undefined || declared === undefined ? null : { label: inputLabel(definition, name, i18n.resolvedLanguage) ?? declared.label, accepts: declared.accepts };
    },
    [loadedProcess, focus.steps, i18n.resolvedLanguage],
  );
  // The review that draws each change set: earlier steps' results link there instead of drawing it again (round 6).
  const changeSetReviewByIds = useMemo(() => changeSetReviews(entries), [entries]);
  const changeSetReviewAt = useCallback((changeSetId: string, after?: number) => {
    const reviews = changeSetReviewByIds.get(changeSetId) ?? [];
    return (after === undefined ? reviews.at(-1) : reviews.find((review) => review > after)) ?? null;
  }, [changeSetReviewByIds]);
  // Without a later review, the newest step output of a change set draws it: earlier ones link there (19 Nov 09:44).
  const changeSetOutputByIds = useMemo(() => changeSetOutputs(entries), [entries]);
  const changeSetOutputAt = useCallback((changeSetId: string) => changeSetOutputByIds.get(changeSetId) ?? null, [changeSetOutputByIds]);
  const requestInStep = followsWorkflow && focus.current?.state === "waitingForYou" ? focus.waitingRequest : null;
  const stepOutputEntries = useMemo(() => new Set(entries.flatMap((entry) => (entry.payload.kind === "step_output" ? [entry.number] : []))), [entries]);
  const outputsInStep = useMemo(() => new Set(requestInStep?.payload.kind === "human_step_requested" ? requestInStep.payload.inputs.flatMap((input) => input.from_entry ?? []) : []), [requestInStep]);
  // The entry this page's message box last posted, which the log follows to (WA-14 T9).
  const [sentEntry, setSentEntry] = useState<number | null>(null);
  // Where the log keeps the view: a waiting step holds it until the viewer asks something after it asked (26 Nov).
  const logFollow = logFollowPlace(requestInStep, entries, people.currentUserId);
  // The Run page in its scroll pane and its message box below the steps.
  const [page, setPage] = useState<HTMLDivElement | null>(null);
  const [composer, setComposer] = useState<HTMLDivElement | null>(null);
  // While a review waits, the review has the room: the message box comes back as `useReviewComposer` says (#255).
  const reviewComposer = useReviewComposer(requestInStep, overview.needs.llm, overview.projectId, page, composer);
  const stepName = useCallback((stepKey: string | null, step: string | null = null) => nameOfStep(stepNames, stepKey, step), [stepNames]);
  const context = useMemo((): ThreadContextValue => ({
    threadId,
    overview,
    nameOf: people.nameOf,
    currentUserId: people.currentUserId,
    viewerIsHost,
    highlightedEntry,
    logFollow,
    addressedHostOffer: hostOfferId,
    onForkAt: mayFork ? forkAt : null,
    forks,
    openHumanStepEntry,
    requestInStep: requestInStep?.number ?? null,
    outputsInStep,
    stepOutputEntries,
    supersededRequests: superseded,
    openTurn,
    openRuns,
    runApprovals,
    stepName,
    workflowName: loadedProcess?.workflow.name ?? null,
    workflowNameOf,
    workflowInputsOf,
    stepInputIn,
    changeSetReviewAt,
    changeSetOutputAt,
    stepNameIn,
    currentStep,
    showComposer: reviewComposer.open,
  }), [threadId, overview, people.nameOf, people.currentUserId, viewerIsHost, highlightedEntry, logFollow, hostOfferId, mayFork, forkAt, forks, openHumanStepEntry, requestInStep, outputsInStep, stepOutputEntries, superseded, openTurn, openRuns, runApprovals, stepName, loadedProcess, workflowNameOf, workflowInputsOf, stepInputIn, changeSetReviewAt, changeSetOutputAt, stepNameIn, reviewComposer.open]);

  // Margins beside the steps, while a step asks for them: the steps then span the pane, as margin, column, margin,
  // the column narrowed so both fit (Johannes, 4 Nov 11:11); in a pane too narrow for that, the column as it is.
  const [leftMargin, setLeftMargin] = useState<HTMLDivElement | null>(null);
  const [rightMargin, setRightMargin] = useState<HTMLDivElement | null>(null);
  const [pane, setPane] = useState<HTMLDivElement | null>(null);
  const [marginRequests, setMarginRequests] = useState(0);
  const requestMargins = useCallback(() => {
    setMarginRequests((count) => count + 1);
    return () => { setMarginRequests((count) => count - 1); };
  }, []);
  const marginRoom = useRunMarginsRoom(pane);
  const withMargins = marginRequests > 0 && marginRoom;
  const margins = useMemo(() => (withMargins && leftMargin !== null && rightMargin !== null ? { left: leftMargin, right: rightMargin } : null), [withMargins, leftMargin, rightMargin]);
  // The pane's width, centred on the column: what the steps span with margins.
  const paneWide = { width: "100cqw", marginLeft: "calc(50% - 50cqw)" };
  // Margin, column, margin: the steps and the message box both take the middle column, so the box never covers a
  // margin's pane (usability round 5: at full width it covered the outline's and the context's ends at 1,277 px).
  const marginsGrid = withMargins ? { ...paneWide, gridTemplateColumns: RUN_MARGINS_COLUMNS, columnGap: RUN_MARGINS_GAP } : undefined;
  // The message box's height, so a margin's pane ends above it (usability round 4: it covered the panes' ends).
  const composerHeight = useElementHeight(composer);
  // The height of the scroll pane the Run page sits in, which a margin's pane fits within, not the window's (Sol R13).
  const paneHeight = useScrollPaneHeight(page);
  // The strip the message box sits on; with margins, the middle column only.
  const composerStrip = withMargins ? "pointer-events-auto col-start-2 min-w-0 bg-[var(--app-bg)] pt-2 pb-2" : "bg-[var(--app-bg)] pt-2 pb-2";
  return (
    <ThreadContext.Provider value={context}>
      {/* The Run default's one Runs with, for the header, a failed step and the composer of this view only (S12, #234). */}
      <RunDefaultRouteProvider>
      <div ref={setPage} className="flex min-h-full flex-col gap-4 pb-4" style={{ "--run-composer-height": `${String(composerHeight)}px`, ...(paneHeight === null ? {} : { "--run-pane-height": `${String(paneHeight)}px` }) } as CSSProperties}>
        <ThreadHeader
          status={projection.display_status}
          lastEntryNumber={lastEntryNumber}
          actions={<ThreadActions lastEntryNumber={lastEntryNumber} members={members} runner={runner} />}
        />
        <div ref={log} className="flex-1">
          <EntryLog threadId={threadId} live={live} highlightedEntry={highlightedEntry} addressKey={addressKey} follow={logFollow} sentEntry={sentEntry} />
        </div>
        {/* The steps with the Run page's margins beside them, where the step in view puts its side panes (Johannes, 4 Nov). */}
        <RunMarginsRequestContext.Provider value={requestMargins}>
        <RunMarginsContext.Provider value={margins}>
          <div ref={setPane} aria-hidden="true" className="h-0" style={paneWide} />
          {/* One tree with or without margins, so the steps stay mounted when they come and go (Sol R5). */}
          <div className={withMargins ? "grid justify-center" : undefined} style={marginsGrid}>
            <div ref={setLeftMargin} className={withMargins ? "flex min-w-0 justify-end" : "hidden"} />
            <div className="min-w-0">
              {followsWorkflow ? (
                <WorkflowSteps focus={focus} progress={workflowProgress} runTo={detail.run_to ?? null} runner={runner} listing={listing} lastEntryNumber={lastEntryNumber} addressKey={addressKey} />
              ) : (
                <WorkflowAttach listing={listing} lastEntryNumber={lastEntryNumber} />
              )}
            </div>
            <div ref={setRightMargin} className={withMargins ? "flex min-w-0 justify-start" : "hidden"} />
          </div>
        </RunMarginsContext.Provider>
        </RunMarginsRequestContext.Provider>
        <ThreadMemories projectId={overview.projectId} threadId={threadId} revision={memorySaves} reviewedHere={memoryUnderReview(entries, openHumanStepEntry, state === "closed")} />
        <KeepAsMemory projectId={overview.projectId} threadId={threadId} entries={entries} log={log} />
        {/* Opaque, so the steps scrolled under the message box don't show around it (TR-B1-04); with margins, only
            the middle column is, and the margins' panes beside it stay visible and clickable. */}
        <div ref={setComposer} className={withMargins ? "app-run-message-box pointer-events-none sticky bottom-0 grid justify-center" : "app-run-message-box sticky bottom-0"} style={marginsGrid}>
          {/* One opaque strip, so nothing scrolls under it (image review, 380 px). A message box collapses to its chevron
              at the top left (Johannes, 30 Nov 10:20); collapsed, the box stays mounted, so a draft and the chat's
              destination for "Ask a question" stay (TR-B3-03). */}
          <div className={composerStrip}>
          {overview.needs.llm ? (
            <IconButton label={t(reviewComposer.shown ? "threads.composer.collapse" : "threads.composer.expand")} title={t(reviewComposer.shown ? "threads.composer.collapse" : "threads.composer.expand")} aria-expanded={reviewComposer.shown} onClick={reviewComposer.toggle} className="mb-1 h-5 w-5">
              <DropdownChevron open={!reviewComposer.shown} />
            </IconButton>
          ) : null}
          <div className={reviewComposer.shown ? undefined : "hidden"}>
          {/* The message field for an agent, only where an agent answers (module C's `needs`, IM-THREAD). */}
          {!overview.needs.llm ? (
            <WithoutAgent mayFork={mayFork} atEntry={lastEntryNumber} onFork={() => { forkAt(lastEntryNumber); }} />
          ) : <Composer
            facts={{
              threadState: state,
              posting: actionDecision(overview.viewer, "post_message"),
              replying: actionDecision(overview.viewer, "request_reply"),
              connectorAttached: overview.attachedConnector !== null,
              connectorOnline: overview.connectorOnline,
              routeChosen: overview.settings.route !== null,
              routeUnavailableBecause: overview.routeUnavailableBecause,
              turnOpen: openTurn !== null,
              openTurnAwaitsApproval: openTurn?.displayState === "approval",
              openTurnWaitsForSlot: openTurn?.displayState === "slot",
            }}
            onFork={() => { forkAt(lastEntryNumber); }}
            onSent={setSentEntry}
          />}
          </div>
          </div>
        </div>
      </div>
      </RunDefaultRouteProvider>
    </ThreadContext.Provider>
  );
}
