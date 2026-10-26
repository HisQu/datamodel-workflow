import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import type { ThreadPageBeside } from "../beside/besidePanes";
import Composer from "../composer/Composer";
import KeepAsMemory from "../../memories/keep/KeepAsMemory";
import { useMemberNames } from "../data/useMemberNames";
import { nameOfStep, NO_STEP_NAMES, stepNamesOf } from "../data/stepNames";
import { useThreadOverview } from "../data/useThreadOverview";
import { useThreadProcess } from "../data/useThreadProcess";
import EntryLog from "../entries/EntryLog";
import ForkDialog from "../hosting/ForkDialog";
import HostOfferPanel from "../hosting/HostOfferPanel";
import { useThreadLiveClient, useLiveThread } from "../live/threadLiveContext";
import type { LiveThreadSnapshot } from "../live/threadLiveClient";
import { lastNumberOf } from "../live/threadLog";
import { supersededRequests, threadDisplayStatus, threadStatusFacts } from "../status/threadStatus";
import ThreadActions from "./ThreadActions";
import ThreadHeader from "./ThreadHeader";
import { ThreadContext, type OpenTurnView, type ThreadContextValue } from "./threadPageContext";
import { useStepRunner } from "./useStepRunner";
import WorkflowSteps from "./WorkflowSteps";

/** Entries read when a Thread opens; earlier ones on request. */
const INITIAL_ENTRIES = 100;

export interface ThreadViewProps {
  threadId: string;
  highlightedEntry: number | null;
  /** A host offer to answer, from the offer link. */
  hostOfferId: string | null;
  beside: { readonly open: ThreadPageBeside | null; readonly toggle: (pane: ThreadPageBeside) => void } | null;
}

/** One Thread: header, Workflow steps, the live log and the composer. Embeddable beside a document. */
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

  if (overview.status === "loading") {
    return <LoadingIndicator label={t("threads.page.loading")} className="py-10" />;
  }
  if (overview.status === "failed") {
    return <ErrorNotice error={overview.error} onRetry={reload} className="p-4" />;
  }
  return <LoadedThreadView {...props} overview={overview.value} live={live} />;
}

function LoadedThreadView({ threadId, highlightedEntry, hostOfferId, beside, overview, live }: ThreadViewProps & { overview: ThreadOverview; live: LiveThreadSnapshot | undefined }) {
  const projects = useProjects();
  const client = useThreadLiveClient();
  const people = useMemberNames(overview.projectId);
  const [forkAt, setForkAt] = useState<number | null>(null);
  const process = useThreadProcess(overview.workflow, overview.projectId);
  const loadedProcess = process.state.status === "loaded" ? process.state.value : null;
  const stepNames = useMemo(() => (loadedProcess === null ? NO_STEP_NAMES : stepNamesOf(loadedProcess)), [loadedProcess]);
  const entries = useMemo(() => live?.log.entries ?? [], [live?.log.entries]);
  const facts = threadStatusFacts(overview, live?.state ?? null, entries);
  const lastEntryNumber = Math.max(overview.lastEntryNumber, live === undefined ? 0 : lastNumberOf(live.log));
  const viewerIsHost = people.currentUserId === overview.host;
  const runner = useStepRunner(threadId, lastEntryNumber);
  const mayFork = projects.selectedProjectId !== overview.projectId || chosenProjectPermits(projects, "propose_change");
  const state = facts.state;
  const mayWrite = state === "live" || (state === "saved" && viewerIsHost);
  const liveOpenTurn = live?.state === null || live?.state === undefined ? undefined : live.state.open_turn;
  const openTurn: OpenTurnView | null =
    liveOpenTurn === undefined
      ? overview.openTurn === null ? null : { turnId: overview.openTurn.turnId, state: overview.openTurn.state, stepKey: overview.openTurn.stepKey }
      : liveOpenTurn === null ? null : { turnId: liveOpenTurn.turn_id, state: liveOpenTurn.state, stepKey: liveOpenTurn.step_key };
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
  const context: ThreadContextValue = {
    threadId,
    overview,
    nameOf: people.nameOf,
    currentUserId: people.currentUserId,
    viewerIsHost,
    highlightedEntry,
    onForkAt: mayFork ? setForkAt : null,
    openHumanStepEntry: facts.openHumanStepEntry,
    supersededRequests: superseded,
    mayWrite,
    openTurn,
    stepName: (stepKey, step = null) => nameOfStep(stepNames, stepKey, step),
    workflowName: loadedProcess?.workflow.name ?? null,
    retryFailedStep: (stepKey) =>
      state === "live" && mayWrite && openTurn === null && facts.workflowProgress[stepKey] === "failed"
        ? () => { runner.run(stepKey); }
        : null,
  };

  return (
    <ThreadContext.Provider value={context}>
      <div className="flex min-h-full flex-col gap-4 pb-4">
        {hostOfferId === null ? null : <HostOfferPanel offerId={hostOfferId} lastEntryNumber={lastEntryNumber} />}
        <ThreadHeader
          status={threadDisplayStatus(facts)}
          connectorOnline={live?.state?.connector_online ?? overview.connectorOnline}
          lastEntryNumber={lastEntryNumber}
          actions={<ThreadActions lastEntryNumber={lastEntryNumber} members={members} progress={facts.workflowProgress} runner={runner} beside={beside} />}
        />
        <WorkflowSteps progress={facts.workflowProgress} entries={entries} process={process} runner={runner} />
        <div className="flex-1">
          <EntryLog threadId={threadId} live={live} highlightedEntry={highlightedEntry} />
        </div>
        <KeepAsMemory projectId={overview.projectId} entries={entries} />
        <div className="sticky bottom-0 z-10 pb-2">
          <Composer
            facts={{
              threadState: state,
              viewerIsHost,
              connectorAttached: (live?.state?.attached_connector ?? overview.attachedConnector) !== null,
              connectorOnline: live?.state?.connector_online ?? overview.connectorOnline,
              routeChosen: overview.settings.route !== null,
              answeringPolicy: overview.settings.answering_policy,
              openTurnState: openTurn === null ? undefined : openTurn.state,
            }}
            members={members}
            lastEntryNumber={lastEntryNumber}
            onFork={() => { setForkAt(lastEntryNumber); }}
          />
        </div>
      </div>
      {forkAt === null ? null : <ForkDialog threadId={threadId} threadTitle={overview.title} projectId={overview.projectId} current={{ bindings: overview.bindings, workflow: overview.workflow }} atEntry={forkAt} onClose={() => { setForkAt(null); }} />}
    </ThreadContext.Provider>
  );
}
