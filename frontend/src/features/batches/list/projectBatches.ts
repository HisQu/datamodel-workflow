import { useCallback, useSyncExternalStore } from "react";
import { withinDeadline } from "../../../api/http/deadline";
import { isAbortError } from "../../../api/http/httpClient";
import { listBatches, type BatchListings } from "../../../api/threads/batchListingApi";
import { reportUiError, toUiError } from "../../../errors/uiError";
import { useOpenableProject } from "../../../projects/useOpenableProject";
import { PolledRead } from "../../../shared/loading/polledRead";
import type { LoadState } from "../../../shared/loading/useLoad";

/**
 * A project's batches as last read, the one reader of them for every place that shows their list. Batches are not
 * announced live, so they are read while shown (`PolledRead`), and at once after a write here. A read that fails or
 * takes too long replaces the list by its failure: in a visible window a change shows within 30 seconds, or the list
 * says that it could not be read.
 */
const READ_EVERY_MILLISECONDS = 20_000;
const READ_WITHIN_MILLISECONDS = 10_000;

const LOADING: LoadState<BatchListings> = { status: "loading" };
const projects = new Map<string, PolledRead<LoadState<BatchListings>>>();

async function read(projectId: string, signal: AbortSignal): Promise<LoadState<BatchListings>> {
  try {
    const value = await withinDeadline(READ_WITHIN_MILLISECONDS, signal, (within) => listBatches(projectId, within));
    return { status: "loaded", value };
  } catch (caught) {
    if (isAbortError(caught)) throw caught;
    const error = toUiError(caught);
    reportUiError(error);
    return { status: "failed", error };
  }
}

function batchesOf(projectId: string): PolledRead<LoadState<BatchListings>> {
  let batches = projects.get(projectId);
  if (batches === undefined) {
    batches = new PolledRead({
      read: (signal) => read(projectId, signal),
      initial: LOADING,
      everyMilliseconds: READ_EVERY_MILLISECONDS,
    });
    projects.set(projectId, batches);
  }
  return batches;
}

/** Read the project's batches again now, where they are shown: one was started or changed here. */
export function rereadProjectBatches(projectId: string): void {
  projects.get(projectId)?.reread();
}

/** The project's batches as last read; nothing is read or kept while the person can't open the project. */
export function useProjectBatches(scopeProjectId: string): LoadState<BatchListings> {
  const projectId = useOpenableProject(scopeProjectId);
  const subscribe = useCallback(
    (listener: () => void) => (projectId === null ? () => undefined : batchesOf(projectId).subscribe(listener)),
    [projectId],
  );
  return useSyncExternalStore(subscribe, () => (projectId === null ? LOADING : batchesOf(projectId).current()));
}
