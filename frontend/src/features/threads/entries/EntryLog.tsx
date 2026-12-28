import { useEffect, useLayoutEffect, useMemo, useRef, useState, type RefObject } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import ErrorNotice from "../../../errors/ErrorNotice";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import SpinnerIcon from "../../../ui/feedback/SpinnerIcon";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { jumpTo } from "../../../ui/navigation/jumpTarget";
import { markRead } from "../data/readMarks";
import { logStartOf } from "../live/logStart";
import {
  useLiveConnectionState,
  useLiveRunFacts,
  useThreadLiveClient,
  useTurnProgress,
} from "../live/threadLiveContext";
import { lastNumberOf } from "../live/threadLog";
import type { LiveThreadEntries } from "../live/liveThread";
import type { TurnProgressView } from "../live/turnProgress";
import { scrollPaneOf } from "../../../shared/layout/scrollPane";
import { entryAnchor } from "./entryAnchors";
import { logView, type AgentTurn, type TurnStep } from "./logBlocks";
import {
  atFollowedEnd,
  FOLLOWING,
  pastLogEnd,
  nextLogFollow,
  readMove,
  spotOf,
  startsMoveUp,
  type LogFollow,
  type LogFollowEvent,
  type LogFollowPlace,
  type PaneSpot,
} from "./logFollow";
import NoLiveConnection, { EntriesMayBeOutOfDate } from "./NoLiveConnection";
import { recordsProblem } from "./recordedProblems";
import ThreadEntryView from "./ThreadEntryView";
import UnrecordedOutputsProvider from "./UnrecordedOutputsProvider";
import ToolCallGroupView from "./ToolCallGroupView";
import ToolStepBlockView from "./ToolStepBlockView";

interface EntryLogProps {
  threadId: string;
  /** The log and its delivery (the live entries slice). */
  live: LiveThreadEntries | undefined;
  /** The entry the address names, scrolled to once it is held. */
  highlightedEntry: number | null;
  /** This navigation to the address, new each time a link is followed, also to the same address (F164). */
  addressKey: string;
  /**
   * Where following keeps the view (`logFollowPlace`): the pane's end; the log's newest entry, above a waiting step the
   * viewer asked a question at; or nowhere while that step holds the view (usability round 2, 4 Nov).
   */
  follow: LogFollowPlace;
  /** The entry this page's message box last posted: it asks for the end again, as sending does in T3 Code's chat. */
  sentEntry: number | null;
}

/**
 * The Thread's log, strictly in entry order (threads.md T-1): earlier entries on request,
 * then everything held, then what the running turn is doing. While the reader follows the end,
 * new output keeps the view there, as T3 Code's chat does (logFollow.ts, web-app.md WA-14);
 * the entries shown count as read.
 */
export default function EntryLog({
  threadId,
  live,
  highlightedEntry,
  addressKey,
  follow: place,
  sentEntry,
}: EntryLogProps) {
  const { t } = useTranslation();
  const client = useThreadLiveClient();
  const connection = useLiveConnectionState();
  const endRef = useRef<HTMLDivElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const noticeRef = useRef<HTMLDivElement>(null);
  const paneRef = useRef<HTMLElement | null>(null);
  const follow = useRef<LogFollow>(FOLLOWING);
  // The pane's spot after the last move it was compared at, to tell the reader's moves up from the log's growth.
  const spot = useRef<PaneSpot>({ top: 0, height: 0, view: 0 });
  // What arrived at the end while the reader was elsewhere: new output, or a recorded problem to jump to (#209 4.2).
  const [offer, setOffer] = useState<Offer | null>(null);
  // Each navigation to an entry jumps there once, also to the same address again; the address the Run opened at
  // shows its entry without taking focus from where the person is (F164; Sol r1 S2, S4).
  const jumpedFor = useRef<string | null>(null);
  const openedWith = useRef(addressKey);
  // The sent entry that asked for the end already, and the address whose jump a send then follows past (Sol r1 P2-1).
  const rearmedFor = useRef<number | null>(null);
  const followedPast = useRef<string | null>(null);
  // Where the end is, for the scroll listener: above a waiting step, the log's own end, not the pane's (Sol r1 P2-3).
  const placeRef = useRef(place);
  useLayoutEffect(() => {
    placeRef.current = place;
  }, [place]);
  // Earlier entries read in for an address before the log change where it starts, not its last number (Sol r1 S3).
  const base = live?.log.base ?? 0;
  const lastNumber = live === undefined ? 0 : lastNumberOf(live.log);
  const entries = live?.log.entries;
  const view = useMemo(() => logView(entries ?? []), [entries]);
  // The open turn's own progress: the agent's text, plan and calls; its tool runs show theirs in their blocks (R3-2).
  const openTurnId = useLiveRunFacts(threadId)?.facts.detail.open_turn?.turn_id ?? null;
  const openProgress = useTurnProgress(threadId, openTurnId);
  const previous = useRef({ lastNumber, base, openProgress });
  const start = logStartOf(live, connection);

  useEffect(() => {
    const pane = endRef.current === null ? null : scrollPaneOf(endRef.current);
    paneRef.current = pane;
    if (pane === null) {
      return undefined;
    }
    spot.current = spotOf(pane);
    const onScroll = () => {
      if (readMoveUp(pane, spot)) applyFollow(follow, "movedUp", setOffer);
      const cover = composerCover(endRef.current);
      if (pastLogEnd(pane, endRef.current, placeRef.current, cover)) applyFollow(follow, "movedPastEnd", setOffer);
      applyFollow(
        follow,
        atFollowedEnd(pane, endRef.current, placeRef.current, cover) ? "reachedEnd" : "leftEnd",
        setOffer,
      );
    };
    const onInput = (event: Event) => {
      if (startsMoveUp(event, pane)) applyFollow(follow, "movedUp", setOffer);
    };
    pane.addEventListener("scroll", onScroll, { passive: true });
    pane.addEventListener("wheel", onInput, { passive: true });
    pane.addEventListener("keydown", onInput);
    return () => {
      pane.removeEventListener("scroll", onScroll);
      pane.removeEventListener("wheel", onInput);
      pane.removeEventListener("keydown", onInput);
    };
  }, [start]);

  useLayoutEffect(() => {
    const appended = lastNumber > previous.current.lastNumber;
    const prepended = base < previous.current.base && !appended;
    const streamed = openProgress !== previous.current.openProgress && openProgress !== undefined;
    const problem = appended ? newestProblem(entries ?? [], previous.current.lastNumber) : null;
    // This page's own message, once held, asks for the end again, also after reading elsewhere or following an address
    // that has landed (Bärbel's session, 26 Nov); another tab's send moves no one (Sol r1 P2-2).
    // A send while an address's entry is still being read waits until the jump to it has landed (Sol r2).
    const addressPending = highlightedEntry !== null && jumpedFor.current !== addressKey;
    const sent = !addressPending && sentEntry !== null && sentEntry <= lastNumber && rearmedFor.current !== sentEntry;
    if (sent) rearmedFor.current = sentEntry;
    previous.current = { lastNumber, base, openProgress };
    const pane = paneRef.current;
    // A move up no scroll event has reported yet still wins over the output that arrives with it.
    if (pane !== null && readMoveUp(pane, spot)) applyFollow(follow, "movedUp", setOffer);
    if (sent) {
      applyFollow(follow, "followEnd", setOffer);
      if (highlightedEntry !== null) followedPast.current = addressKey;
    }
    if ((appended || streamed) && follow.current.mode === "released") {
      setOffer((shown) => (problem !== null ? { kind: "problem", entry: problem } : (shown ?? { kind: "end" })));
    }
    if (highlightedEntry !== null && jumpedFor.current !== addressKey) {
      // In this log only: another tab may show another Thread with the same entry number (F90).
      const element = logRef.current?.querySelector<HTMLElement>(`[id="${entryAnchor(highlightedEntry)}"]`) ?? null;
      if (element !== null) {
        jumpedFor.current = addressKey;
        // In the middle; an entry taller than the log's pane from its top, so its beginning, such as a decided review's
        // decisions, is what the reader lands on (#242 at 380 px), below the notice that stays in view over the log.
        const covered = noticeRef.current?.offsetHeight ?? 0;
        element.style.scrollMarginTop = covered === 0 ? "" : `${String(covered)}px`;
        jumpTo(element, pane !== null && element.offsetHeight > pane.clientHeight - covered ? "start" : "center", {
          takeFocus: addressKey !== openedWith.current,
        });
        return;
      }
    }
    if (
      !prepended &&
      follow.current.mode === "following" &&
      place !== "held" &&
      (highlightedEntry === null || followedPast.current === addressKey)
    ) {
      // A recorded problem's explanation is shown, not scrolled past to the steps below it; the reader then reads it
      // (#209 4.2). In the middle, so a tall entry or the message box can't hide it.
      const shown = problem === null ? null : explanationOf(logRef.current, problem);
      if (shown !== null) {
        const from = pane?.scrollTop ?? 0;
        shown.scrollIntoView({ block: "center" });
        if (pane !== null && pane.scrollTop < from - 1) applyFollow(follow, "movedUp", setOffer);
      } else {
        endRef.current?.scrollIntoView({ block: "end" });
      }
      if (pane !== null) spot.current = spotOf(pane);
    }
    // Output that arrives while the reader is elsewhere moves the end away from them.
    if (pane !== null && follow.current.mode === "released")
      applyFollow(
        follow,
        atFollowedEnd(pane, endRef.current, place, composerCover(endRef.current)) ? "reachedEnd" : "leftEnd",
        setOffer,
      );
  }, [lastNumber, base, highlightedEntry, addressKey, openProgress, place, sentEntry, entries]);

  useEffect(() => {
    if (lastNumber > 0 && document.visibilityState === "visible") {
      markRead(threadId, lastNumber);
    }
  }, [threadId, lastNumber]);

  // The same element while the entries stay, so the running turn's progress renders only its own block (M4 P3).
  const blocks = useMemo(
    () => (
      <ol className="space-y-2" aria-label={t("threads.log.label")}>
        {view.blocks.map((block) =>
          block.kind === "toolStep" ? (
            <ToolStepBlockView key={block.request.number} block={block} />
          ) : block.kind === "toolCalls" ? (
            <ToolCallGroupView
              key={block.calls[0]?.number}
              block={block}
              threadId={threadId}
              highlightedEntry={highlightedEntry}
            />
          ) : (
            <ThreadEntryView
              key={block.entry.number}
              entry={block.entry}
              turnStep={turnStepOf(block.entry, view.turnSteps)}
              agentTurn={agentTurnOf(block.entry, view.agentTurns)}
              reviewed={
                block.entry.payload.kind === "human_input"
                  ? view.reviewed.get(block.entry.payload.answers_entry)
                  : undefined
              }
              request={
                block.entry.payload.kind === "human_input"
                  ? entries?.find(
                      (entry) =>
                        block.entry.payload.kind === "human_input" &&
                        entry.number === block.entry.payload.answers_entry,
                    )?.payload
                  : undefined
              }
            />
          ),
        )}
      </ol>
    ),
    [view, entries, threadId, highlightedEntry, t],
  );

  if (live === undefined || start !== "started") {
    return start === "noConnection" ? (
      <NoLiveConnection text={t("threads.log.noConnection")} />
    ) : (
      <LoadingIndicator label={t("threads.log.loading")} className="py-10" />
    );
  }

  return (
    <div ref={logRef} className="space-y-2">
      {connection.status !== "open" && live.log.entries.length > 0 ? (
        <EntriesMayBeOutOfDate noticeRef={noticeRef} />
      ) : null}
      {live.log.base > 0 ? (
        <div className="flex justify-center">
          <AppButton
            variant="ghost"
            size="xs"
            disabled={live.loadingEarlier}
            onClick={() => {
              void client.loadEarlier(threadId);
            }}
          >
            {live.loadingEarlier ? t("common.loading") : t("threads.log.earlier", { count: live.log.base })}
          </AppButton>
        </div>
      ) : null}
      {live.log.violations.length > 0 ? (
        <StatusMessage tone="warning" title={t("threads.log.orderBrokenTitle")}>
          {t("threads.log.orderBrokenBody", { count: live.log.violations.length })}
        </StatusMessage>
      ) : null}
      {live.error === null ? null : <ErrorNotice error={live.error} />}
      {live.earlierError === null ? null : <ErrorNotice error={live.earlierError} />}
      <UnrecordedOutputsProvider threadId={threadId} entries={entries ?? []}>
        {blocks}
      </UnrecordedOutputsProvider>
      {openProgress === undefined ? null : <LiveTurnProgress progress={openProgress} />}
      {live.delivery === "refilling" ? <LoadingIndicator label={t("threads.log.refilling")} /> : null}
      {offer === null ? null : (
        <div className="sticky bottom-[calc(var(--run-composer-height,0px)_+_0.5rem)] flex justify-center">
          <AppButton
            variant="secondary"
            size="xs"
            onClick={() => {
              setOffer(null);
              const problem = offer.kind === "problem" ? explanationOf(logRef.current, offer.entry) : null;
              if (problem !== null) {
                jumpTo(problem, "center");
                return;
              }
              applyFollow(follow, "followEnd", setOffer);
              if (endRef.current !== null) jumpTo(endRef.current, "end", { takeFocus: false });
            }}
          >
            {t(offer.kind === "problem" ? "threads.log.newProblem" : "threads.log.newEntries")}
          </AppButton>
        </div>
      )}
      {/* The composer below sticks over the end: a large scroll margin scrolls past it to the steps below; above a
          waiting step, one the composer's height keeps the newest entry in view just above it. */}
      <div
        ref={endRef}
        aria-hidden="true"
        className={
          place === "newestEntry"
            ? "h-px scroll-mb-[calc(var(--run-composer-height,0px)+1rem)]"
            : "h-px scroll-mb-[100vh]"
        }
      />
    </div>
  );
}

/** What the jump button offers: the end, or a problem recorded while the reader was elsewhere. */
type Offer = { readonly kind: "end" } | { readonly kind: "problem"; readonly entry: number };

function applyFollow(
  follow: RefObject<LogFollow>,
  event: LogFollowEvent,
  setOffer: (offer: Offer | null) => void,
): void {
  follow.current = nextLogFollow(follow.current, event);
  if (follow.current.mode === "following") setOffer(null);
}

/** Whether the pane moved up since `spot`, which then moves on to where the pane is. */
function readMoveUp(pane: HTMLElement, spot: RefObject<PaneSpot>): boolean {
  const move = readMove(spot.current, spotOf(pane));
  spot.current = move.spot;
  return move.up;
}

/** The newest entry after `after` that records a problem. */
function newestProblem(entries: readonly ThreadEntry[], after: number): number | null {
  return entries.findLast((entry) => entry.number > after && recordsProblem(entry))?.number ?? null;
}

/** Where the log explains the problem entry `number` records: its recorded-problem notice, or else its entry or tool step block. */
function explanationOf(log: HTMLElement | null, number: number): HTMLElement | null {
  const block =
    log?.querySelector<HTMLElement>(`[id="${entryAnchor(number)}"], [data-entry="${String(number)}"]`) ?? null;
  return block?.querySelector<HTMLElement>("[data-recorded-problem]") ?? block;
}

/** The agent turn that wrote an answer or output, for who answered (F70). */
function agentTurnOf(entry: ThreadEntry, agentTurns: ReadonlyMap<string, AgentTurn>): AgentTurn | null {
  const { payload } = entry;
  return payload.kind === "step_output" || payload.kind === "turn_finished"
    ? (agentTurns.get(payload.turn_id) ?? null)
    : null;
}

/** The step whose turn wrote an output, for its title. */
function turnStepOf(entry: ThreadEntry, turnSteps: ReadonlyMap<string, TurnStep>): TurnStep | null {
  const { payload } = entry;
  return payload.kind === "step_output" || payload.kind === "turn_finished"
    ? (turnSteps.get(payload.turn_id) ?? null)
    : null;
}

/** What the running turn has written and called so far; replaced by its result. */
function LiveTurnProgress({ progress }: { progress: TurnProgressView }) {
  const { t } = useTranslation();
  return (
    <div className="app-card space-y-2 border-l-4 border-l-[var(--app-accent)] p-3" aria-live="polite">
      <p className="app-title flex items-center gap-2 text-sm font-semibold">
        <SpinnerIcon className="h-4 w-4" />
        {t("threads.progress.working")}
      </p>
      {progress.messages
        .filter((text) => text !== "")
        .map((text, index) => (
          <p key={String(index)} className="app-text whitespace-pre-wrap text-sm">
            {text}
          </p>
        ))}
      {progress.plan.length === 0 ? null : (
        <ul className="app-text-muted space-y-0.5 text-xs">
          {progress.plan.map((step, index) => (
            <li key={`${String(index)}-${step.content}`}>
              {t(`threads.progress.planStatus.${step.status}`)} · {step.content}
            </li>
          ))}
        </ul>
      )}
      {progress.toolCalls.length === 0 ? null : (
        <details>
          <summary className="app-text-muted cursor-pointer text-xs">
            {t("threads.progress.toolCalls", { count: progress.toolCalls.length })}
          </summary>
          <ul className="app-text-muted mt-1 space-y-0.5 text-xs">
            {progress.toolCalls.map((call) => (
              <li key={call.tool_call_id}>
                {call.title} · {t(`threads.progress.toolStatus.${call.status}`)}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

/** The message box's height over the pane's bottom, as the Run page sets it (`--run-composer-height`); 0 without one. */
function composerCover(end: HTMLElement | null): number {
  if (end === null) return 0;
  const height = Number.parseFloat(getComputedStyle(end).getPropertyValue("--run-composer-height"));
  return Number.isFinite(height) ? height : 0;
}
