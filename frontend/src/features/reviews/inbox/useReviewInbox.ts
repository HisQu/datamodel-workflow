import { useCallback, useSyncExternalStore } from "react";
import { isAbortError } from "../../../api/http/httpClient";
import { getInbox, type Inbox } from "../../../api/content/reviewCollaborationApi";
import { reportUiError, toUiError } from "../../../errors/uiError";
import { useProjectList } from "../../../projects/projectContext";
import type { LoadState } from "../../../shared/loading/useLoad";
import { onChangeSetsChanged } from "../../changeSets/changeSetEvents";

/**
 * The project's review inbox (CU-10's sections, ADR-0031 D4), the one reader of it for every
 * view that shows it: the Threads sidebar, which is the inbox (F108), and the badge on the
 * Threads tab, so both always show the same snapshot. As the host offers' inbox
 * (`incomingHostOffers`): read while shown, again every two minutes while the window is
 * visible and when it gets the focus back, and whenever a change set changes here or in the
 * other pane, so "My open proposals" shows a proposal as soon as it is saved (TR-B3-04). A
 * failed re-read keeps what was read; only a first read that fails shows the failure.
 */

const READ_EVERY_MILLISECONDS = 120_000;

interface ProjectInboxEntry {
  state: LoadState<Inbox>;
  readonly listeners: Set<() => void>;
  reading: AbortController | null;
  stop: (() => void) | null;
}

const LOADING: LoadState<Inbox> = { status: "loading" };
const inboxes = new Map<string, ProjectInboxEntry>();
/** Told of every inbox's change, and never a reason to read one (`useHeldReviewInbox`). */
const onlookers = new Set<() => void>();

function notify(entry: ProjectInboxEntry, state: LoadState<Inbox>): void {
  entry.state = state;
  for (const listener of [...entry.listeners, ...onlookers]) listener();
}

function read(projectId: string): void {
  const entry = inboxes.get(projectId);
  if (entry === undefined) return;
  entry.reading?.abort();
  const controller = new AbortController();
  entry.reading = controller;
  getInbox(projectId, controller.signal).then(
    (value) => {
      if (controller.signal.aborted) return;
      entry.reading = null;
      notify(entry, { status: "loaded", value });
    },
    (caught: unknown) => {
      if (controller.signal.aborted || isAbortError(caught)) return;
      entry.reading = null;
      const error = toUiError(caught);
      reportUiError(error);
      if (entry.state.status !== "loaded") notify(entry, { status: "failed", error });
    },
  );
}

/** How long a burst of changes waits to be read once: Settle all announces one placement change per Run. */
const REREAD_AFTER_MILLISECONDS = 400;
const rereads = new Map<string, number>();

/** Read it again past a read already on its way, after what it serves changed (a settle): once per burst of changes. */
export function rereadReviewInbox(projectId: string): void {
  window.clearTimeout(rereads.get(projectId));
  rereads.set(
    projectId,
    window.setTimeout(() => {
      rereads.delete(projectId);
      read(projectId);
    }, REREAD_AFTER_MILLISECONDS),
  );
}

/** Read it again as a view shows it, unless a read is already on its way (the first one, say). */
export function revalidateReviewInbox(projectId: string): void {
  if (inboxes.get(projectId)?.reading === null) read(projectId);
}

function subscribeTo(projectId: string, listener: () => void): () => void {
  let entry = inboxes.get(projectId);
  if (entry === undefined) {
    entry = { state: LOADING, listeners: new Set(), reading: null, stop: null };
    inboxes.set(projectId, entry);
  }
  const shown = entry;
  shown.listeners.add(listener);
  if (shown.listeners.size === 1) {
    const again = () => {
      read(projectId);
    };
    const timer = setInterval(() => {
      if (!document.hidden) again();
    }, READ_EVERY_MILLISECONDS);
    window.addEventListener("focus", again);
    const unsubscribe = onChangeSetsChanged(again);
    shown.stop = () => {
      clearInterval(timer);
      window.removeEventListener("focus", again);
      unsubscribe();
    };
    again();
  }
  return () => {
    shown.listeners.delete(listener);
    if (shown.listeners.size > 0) return;
    // Nobody shows this project's inbox any more: forget it.
    shown.reading?.abort();
    shown.stop?.();
    inboxes.delete(projectId);
    for (const onlooker of onlookers) onlooker();
  };
}

function lookOn(listener: () => void): () => void {
  onlookers.add(listener);
  return () => {
    onlookers.delete(listener);
  };
}

/** The project's inbox while some view shows it, else `null`: it is read for that view, never for the caller. */
export function useHeldReviewInbox(projectId: string | null): Inbox | null {
  return useSyncExternalStore(lookOn, () => {
    const state = projectId === null ? undefined : inboxes.get(projectId)?.state;
    return state?.status === "loaded" ? state.value : null;
  });
}

/**
 * The project's inbox as it was last read; `null` without a project, and while the window believes `scopeProjectId`
 * refused (WA-15) or may not open it, as the DMW core for anyone but an administrator: then nothing is read either, and
 * one that opens again is read anew.
 */
export function useReviewInbox(scopeProjectId: string | null): LoadState<Inbox> | null {
  const { believed, mayChoose } = useProjectList();
  const known = scopeProjectId === null ? null : believed(scopeProjectId);
  const closed = known !== null && (known.kind === "refused" || !mayChoose(known.summary));
  const projectId = closed ? null : scopeProjectId;
  const subscribe = useCallback(
    (listener: () => void) => (projectId === null ? () => undefined : subscribeTo(projectId, listener)),
    [projectId],
  );
  const snapshot = useCallback(
    () => (projectId === null ? null : (inboxes.get(projectId)?.state ?? LOADING)),
    [projectId],
  );
  return useSyncExternalStore(subscribe, snapshot);
}
